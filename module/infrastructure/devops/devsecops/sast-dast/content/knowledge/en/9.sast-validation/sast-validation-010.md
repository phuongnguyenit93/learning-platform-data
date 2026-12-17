# Feeding Verification Results Back Into Rules and Analysis Models

## Lesson Objectives

**SAST validation** does not stop at reading an alert, labeling it *true positive* or *false positive*, and closing the ticket. The greater value lies in turning verified evidence into **testable improvements**: tuning detection rules, updating **source–sink–sanitizer–propagation** models, adding regression fixtures, documenting unsupported scope, and rolling changes out into CI/CD under control.

In the **DEVSECOPS_SAST_DAST** module, SAST analyzes source code or program representations, while DAST like **ZAP** observes running applications. **Semgrep** and **CodeQL** help detect dangerous patterns and data flows, yet both depend on rules, models, and the analyzed code scope. Manual or dynamic verification results provide facts to improve SAST; conversely, a dynamic test failing to reproduce a bug **does not automatically prove** the static alert is wrong.

After this lesson, you can:

1. Collect and classify verification evidence into **TP, FP, FN, inconclusive, scan failure, and coverage gap**.
2. Turn each outcome into concrete actions for **rules, queries, model libraries, test suites, and alert policies**.
3. Design **positive/negative/edge** fixtures proving a refinement cuts FPs without dropping existing TPs.
4. Organize feedback loops for **Semgrep** and **CodeQL**, accounting for frameworks/wrappers and analysis limits.
5. Deploy changes into CI/CD with before–after measurements, reviews, rollbacks, and traceable decision logs.

> Paths, files, apps, and results in examples are simulated. Run DAST tests strictly on authorized assets and windows; never use real data or place tokens, cookies, and secrets into fixtures/reports.

## 1. Why Feed Verification Results Back Into Models?

Consider a common cycle:

~~~mermaid
flowchart TD
    A["Run SAST on recorded commit and rule version"] --> B["Collect findings + coverage + analysis errors"]
    B --> C["Triage: read code, source–sink, runtime conditions"]
    C --> D["Verify via review, suitable tests, authorized DAST"]
    D --> E{"Evidence-based conclusion"}
    E -->|TP| F["Fix code and add positive regression"]
    E -->|FP| G["Refine rule/model and add negative regression"]
    E -->|FN| H["Expand source, sink, data-flow, or coverage"]
    E -->|Unclear| I["Keep needs-investigation, gather more evidence"]
    E -->|Scan error| J["Fix parser/build/extraction, re-check scope"]
    F --> K["Run rule tests + application tests"]
    G --> K
    H --> K
    J --> K
    K --> L{"Meets criteria with no regressions?"}
    L -->|No| M["Analyze diff, adjust under control"]
    M --> K
    L -->|Yes| N["Review, release rule/model, monitor in CI"]
    N --> A
~~~

This loop has **two distinct fix tracks**:

- **Application fix:** a real finding is resolved via code/config/operational controls and app regression tests.
- **Analysis fix:** rules/queries/models are expanded or narrowed to accurately reflect the semantics the team wants to detect, backed by dedicated tool regression tests.

Closing a ticket because code was fixed **does not mean** the rule learned to catch similar variants. Conversely, disabling a rule to eliminate one FP **does not fix** real vulnerabilities if the rule caught other TPs. Both change types must be managed independently yet linked via IDs and evidence.

### 1.1. Example of a Recurring Gap

An SQL injection rule matches only directly:

~~~java
String sql = "SELECT id FROM orders WHERE owner = '" + owner + "'";
jdbc.queryForList(sql);
~~~

During a verification round, the team also confirms a dangerous data path through `OrderQueryBuilder.build(owner)` and `JdbcTemplate.queryForList(...)`, yet the rule stays silent. This is a **false negative against the goal “untrusted data reaching unparameterized SQL,”** if that goal is agreed upon.

If the team fixes only `OrderQueryBuilder` in the product without adding fixtures and expanding propagation models, other variants can continue going undetected. That is why verification outcomes must feed back into rulesets.

## 2. Lock Down Accurate Labels Before Changing Rules

### 2.1. Separating Detection Results from Handling Decisions

| Label | Required Condition | Usually Appropriate Action |
| --- | --- | --- |
| **True positive (TP)** | Alert reflects violating behavior within rule contract, with evidence on evaluated code revision | Fix root cause; add or keep **positive regression test** |
| **False positive (FP)** | Alert does not hold per rule contract and proven actual semantics | Narrow pattern/model, improve context; add **negative regression test** |
| **False negative (FN)** | Real bug exists within required scope yet rule/query fails to emit expected result | Add **positive test** for missed case; locate rule/model gap |
| **Needs investigation** | Missing evidence, call paths, or key unverified assumptions | Keep open, assign owner and next check step |
| **Coverage incomplete** | Code, language, module, propagation, or risk class uncovered by scanner | Log gap; fix setup/models, add test techniques |
| **Scan failed / not executed** | Parser, build, extraction, query, or job errored/never ran | Fix infra or commands; never mark negative result |
| **Risk accepted** | Real risk temporarily or conditionally approved by authority | Govern time-bound exception, never relabel TP as FP |
| **Fixed / verified fixed** | Code changed and bug confirmed absent per defined criteria | Keep regressions to prevent reintroduction |

An alert **not reproduced** in DAST may still be TP, FP, or inconclusive: differing build versions, uncalled routes, missing permissions, differing feature flag states, or probes not reaching the right code path. Negative runtime evidence holds value only within **tested scope and conditions**.

### 2.2. Ground Truth Must Be Independent of Scanners

Do not take `severity: HIGH` or finding counts as proof a vulnerability exists. When verifying a case:

1. Identify the **security goal** (e.g., untrusted data must not enter SQL syntax).
2. Identify data **sources**, transformations, dangerous usages, and conditions that must hold.
3. Cross-check **API/framework semantics**: SQL binders, logger wrappers, serializers, encoders, permission checks.
4. Verify commit/build and whether a real execution path reaches that feature.
5. When needed, run unit/integration tests or scoped authorized DAST; keep minimal evidence.
6. Have a reviewer check the conclusion and record confidence/remaining assumptions.

**Ground truth** here is a conclusion supported by reasoning and evidence; a working exploit is not mandatory. For properties like key management, randomness, authorization logic, or rare branches, hitting an endpoint alone does not prove safety.

### 2.3. The “Unclear” State Must Exist

Do not force every finding into TP or FP just to boost triage rates. For instance, a `sanitize()` function sits in an unread internal package or a route is enabled only for another tenant. When semantics remain unverified, record:

- Known part: source, sink, preliminary dataflow path, visible configs.
- Unknown part: helper behavior, access permissions, or exact version.
- Next step: helper code review, integration tests, API docs.
- Owner and review deadline.

In particular, a **model gap** does not automatically turn a finding into an FP. A path may be infeasible; or the scanner may simply not yet model the sanitizer or data accurately.

## 3. Evidence Records Must Suffice to Improve and Reproduce

A good feedback item connects **finding → verification evidence → cause of accuracy/error → rule/model change → regression tests → release version**.

### 3.1. Minimum Information Fields

| Group | Fields to Store | Meaning |
| --- | --- | --- |
| **Identifiers** | Finding ID, rule/query ID, severity, CWE if fitting, owner | Avoid mixing findings/bug classes |
| **Code source** | Repository, commit, branch/build, module, file/line | Reproduce accurately |
| **Tools** | Semgrep/CodeQL version, rule/pack version, config, language | Compare results by version |
| **Data path** | Source, sink, wrappers, sanitizers, branch conditions | Pinpoint conclusion basis |
| **Evidence** | Minimal code snippet, unit tests, review, DAST run ID if any | Verifiable without leaking secrets |
| **Conclusion** | TP/FP/FN/unknown/coverage gap, reviewer, date | Do not merge status with risk level |
| **Analysis cause** | Overly broad pattern, missing source/sink/model, parser error, duplicate... | Decide needed change type |
| **Planned change** | Rule diff, model diff, fixture ID, impact check | Turn knowledge into testable tasks |
| **Governance** | Issue/PR, exception approval, review SLA, rollback owner | Traceability in CI/CD |

Never store **Authorization headers, passwords, keys, reset tokens, or customer data** in public fixtures. If real evidence contains sensitive data, restrict access, redact secrets, and follow retention policies.

### 3.2. Feedback Record Template

~~~yaml
# Example feedback record; not an official scanner configuration format.
validation_feedback:
  id: "VAL-SAST-042"
  finding_id: "FINDING-EXAMPLE-18"
  repository: "order-api"
  commit: "abc1234"
  scanner: "CodeQL"
  scanner_version: "<record actual version>"
  rule_id: "example/java/sql-injection"
  rule_pack_version: "R-17"
  verification:
    verdict: "FALSE_NEGATIVE"
    method: "manual-code-review-and-authorized-integration-test"
    evidence_ref: "EVIDENCE-042-REDACTED"
    validated_by_role: "AppSec reviewer"
    uncertainty: "none for this fixture"
  analysis:
    source: "Spring @RequestParam owner"
    sink: "custom SQL runner"
    suspected_gap: "missing summary model for wrapper"
  change_request:
    model_owner: "AppSec rule maintainers"
    positive_fixture: "FN-WRAPPER-042"
    negative_fixture: "N-BIND-PARAM-042"
    expected_action: "add model and prove no new FP"
  lifecycle:
    status: "OPEN"
    proposed_rule_version: "R-18"
~~~

In the example above, `FALSE_NEGATIVE` is a **real bug case missed by the rule**, not a CodeQL-emitted finding; `finding_id` can be the ID of an independent verification issue. In practice, cleanly separate IDs for **scan runs**, **verification cases**, and **findings** to avoid wrong inferences.

## 4. Analyze Root Causes Before Modifying Rules/Models

Verification outcomes feed back not as “the tool is wrong,” but as **testable technical hypotheses**.

### 4.1. Mapping Conclusions to Root Causes

| Symptom | Possible Analysis Cause | Appropriate Change | Mandatory Evidence |
| --- | --- | --- | --- |
| FP on safe API call | Pattern matches method name without distinguishing overloads/object types | Narrow sink by signature or semantics | Negative fixture closely resembling positive |
| FP when parameter binding is used | Scanner misunderstands wrapper keeping data separate from SQL | Model exact wrapper semantics; avoid blanket suppressions | Safe bind test and unsafe concat test |
| FP when data passed a real sanitizer | Missing or flawed sanitizer model | Add sanitizer for the **exact sink/context** | Valid sanitizer test and insufficient filter test |
| FN on REST-annotated input | Source model misses `@RequestParam`/`@RequestBody` or equivalent library | Expand sources per framework/mode | Positives per source and API version |
| FN calling side-effecting wrapper | Sink model lacks internal method | Add sink and test conditions | Positive via wrapper, negative on safe method |
| FN when variable crosses helpers | Missing propagation/summary or inter-procedural limits | Add summary, adjust analysis depth if tool supports | Positive via helper, negative without taint flow |
| FN because module unscanned | Wrong build/extraction/parser or exclude | Fix setup or planned scope | Extraction logs, post-fix file/module coverage |
| Many findings for one bug | Query returns multiple paths/traces, rule overlap, duplicate logic | Group results or change identifier logic | Before/after root-cause comparison |
| FP in undeployed code | Rule lacks environment context or test fixtures | Scope classification, narrowly reasoned suppression | Build/deploy path evidence |
| Fixed code continues alerting | Scanner runs on wrong commit, stale cache/DB, or faulty rule | Fix provenance, rescan, tune if needed | Commit, build hash, and full query results |

**Diagnose before suppressing:** an alert can be syntactically right yet lack real impact; understand the rule contract to pick the right label. Never delete a rule merely because many results need triage.

### 4.2. Fixing Setup Differs from Fixing Analysis Models

With **Semgrep**, a rule declaring `languages: [python]` cannot detect Java. With **CodeQL**, if the database lacks a Spring module due to a build/extraction error, adding sources/sinks for that module **will not fix** code absent from the database.

Check order should be:

1. Right repository, commit, source root, language, and toolchain?
2. Did parser/extraction capture all needed files, modules, and frameworks?
3. Were rules/queries loaded and applied?
4. Do source, sink, and propagation fall within the active engine/mode's capabilities?
5. If those four pass, then conclude rule or semantic model updates are needed.

A **scan that failed to run** is not an FN in a benchmark matrix, as the scanner never evaluated the case. It is an **execution error/coverage gap** to resolve and re-test.

## 5. End-to-End Case: Validating SQL Injection in Java/Spring

This is a simulated app using **Spring MVC** and **JdbcTemplate**, solely illustrating technical feedback from verification into SAST.

### 5.1. Buggy Code: Data Becomes SQL Syntax

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {
    private final JdbcTemplate jdbc;

    OrderController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/example/orders")
    List<Map<String, Object>> list(@RequestParam String owner) {
        String sql = "SELECT id FROM orders WHERE owner = '" + owner + "'";
        return jdbc.queryForList(sql);
    }
}
~~~

**Source:** `owner` value from HTTP query parameter, treated as untrusted. **Sink:** `jdbc.queryForList(sql)` executes the SQL statement. Here data is concatenated directly into query syntax; if the endpoint is deployed and input reaches the call path, this is a clear SQL injection signal needing remediation.

You do not need to send attack payloads to real environments to prove the SQL string is concatenated from input. Code review and unit tests on synthetic data already provide evidence for API misuse.

### 5.2. Contrasting Safe Code: Parameter Binding

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;

final class SafeOrderRepository {
    private final JdbcTemplate jdbc;

    SafeOrderRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<Map<String, Object>> byOwner(String owner) {
        return jdbc.queryForList(
                "SELECT id FROM orders WHERE owner = ?",
                owner);
    }
}
~~~

With the Spring JDBC semantics of `JdbcTemplate.queryForList(String sql, Object... args)`, `owner` is bound separately rather than concatenated into SQL syntax. This is a **negative fixture for the flaw class “SQL query built from input via concatenation”**; it does not prove the entire repository lacks authorization, data, or configuration issues.

### 5.3. TP, FP, and FN Scenarios on the Same Feature

| Observation | Verifiable Conclusion | Feedback to Perform |
| --- | --- | --- |
| Rule catches concatenating `owner` into `sql` | **TP** if call path and API match analyzed | Keep positive fixture; fix via parameter binding |
| Rule also alerts `SafeOrderRepository.byOwner` | **FP** if rule targets SQL injection via input concat | Add negative fixture; distinguish overloads and binding syntax |
| Rule misses variant calling `SqlBuilder.buildUnsafe(owner)` | **FN** against contract covering flows through helpers | Add positive fixture; model summary/propagation |
| Controller sits in module unextracted by CodeQL | **Coverage gap** | Fix build/extraction, do not count as TN |
| ZAP on staging does not reproduce using unprivileged account | **Insufficient evidence to conclude FP** | Check roles, builds, endpoints, DAST scope, and code paths |
| Bug fixed yet report still points to old commit | Possible **provenance/caching issue** | Check commit and DB/scan artifacts, then re-run |

### 5.4. Three Distinct Changes After Verification

Suppose the current SAST rule matches only direct string concatenation inside `queryForList`, while real code builds the string in a variable beforehand. Independent verification identifies an FN.

The team should not just “turn on all SQL rules,” but rather:

1. **Fix the application** via parameter binding or suitable APIs.
2. **Add positive regressions** for cases where data passes through variables/`SqlBuilder`.
3. **Expand rules/models** to trace relevant paths, paired with **negative regressions** for `queryForList(sql, owner)` when `sql` is a parameterized query.

If expansion generates many FPs in other repositories, measure and tune scope before enabling CI blocking.

## 6. Feeding Back Into Semgrep Rules

Semgrep can run **pattern rules** and, in supported languages/modes, **taint rules** describing data sources, sinks, sanitizers, and propagation mechanics. Once a conclusion is verified, pick the **exact rule mechanism needing adjustment**, rather than forcing everything into one pattern.

### 6.1. Illustrative Taint Rule Example in Python

To keep a short fixture without building a Java/Spring app, consider Python using request data to call `eval`. This is a **Semgrep-specific** example, not meant to infer all Java/Spring rules work identically.

~~~yaml
# rules/python-flask-request-eval.yml — small example for learning feedback loops.
rules:
  - id: python-flask-request-eval
    languages: [python]
    severity: ERROR
    message: "Query data from HTTP requests must not reach eval."
    mode: taint
    pattern-sources:
      - pattern: request.args.get(...)
    pattern-sinks:
      - pattern: eval($VALUE)
~~~

Rule specification: for `request.args.get(...)`, mark returned data as untrusted; when it reaches **built-in** `eval` per engine analysis capabilities, alert. This is a **narrowly scoped illustrative rule**, not detecting all request sources or code execution variants.

### 6.2. Creating Labeled Fixtures

~~~python
# rules/python-flask-request-eval.py
from flask import request
import json

def direct():
    # ruleid: python-flask-request-eval
    return eval(request.args.get("expression"))

def via_assignment():
    candidate = request.args.get("expression")
    # ruleid: python-flask-request-eval
    return eval(candidate)

def parse_data():
    candidate = request.args.get("expression")
    # ok: python-flask-request-eval
    return json.loads(candidate)

def constant_only():
    # ok: python-flask-request-eval
    return eval("2 + 2")  # Negative ONLY for this taint rule; eval is not recommended.
~~~

Note **`json.loads` is not a universal sanitizer for every sink**: it is a data parser, not executing strings as Python code. If a string extracted from JSON later flows into `eval`, risk can still exist. Never declare `json.loads` as a sanitizer just to “clear” FPs in every situation.

### 6.3. Independently Verifying False Negative Findings

Suppose a verifier finds a similar branch:

~~~python
def from_form():
    expression = request.form.get("expression")
    return eval(expression)  # Positive case if threat model includes form data.
~~~

The current rule models only `request.args.get(...)` and thus may miss `request.form.get(...)`. If the organization's detection contract includes **request form data**, this is an FN needing feedback. An extension can add the source with dedicated tests:

~~~yaml
# Illustrative snippet replacing only the pattern-sources attribute of the rule.
pattern-sources:
  - pattern: request.args.get(...)
  - pattern: request.form.get(...)
~~~

After changing, preserve the positive `from_form` and all prior fixtures. Also add negatives where form data **does not reach eval**, avoiding flagging every form read as a bug.

Watch out for `request` variable names, import aliases, or other framework wrappers that can prevent pattern matching. When a new FN goes through an alias, verify **semantic sources**, engine scope, and FP trade-offs before broadening too far.

### 6.4. Where to Fix If an FP Is Found?

Suppose the initial rule had an overly generic sink—for instance, **every function call taking a string** treated as code execution. When safe code using `json.loads(candidate)` alerts, the root cause is not a wrong request source; the cause is an **overly broad sink model**.

The right fix usually narrows the sink to **genuinely dangerous APIs**, distinguishing overloads/namespaces where the language permits. Avoid adding sanitizers for all strings or disabling `request.args.get` sources, as that can hide many TPs.

If the answer depends on whether a helper genuinely removes danger:

- Read the helper's implementation and actual inputs/outputs.
- Identify the **exact sink context**: HTML escaping does not mean safety for SQL or `eval`.
- Write **positives** for unprotected paths and **negatives** for proven protected paths.
- Add `pattern-sanitizers` (if supported by rule/engine) only when semantics hold and regressions guard against FNs.

**Local suppression** can be a temporary measure for verified FPs, yet needs rationale, owner, and review deadline. It does not replace fixing models when the same FP recurs across many locations.

### 6.5. Run Regression Tests, Not Just App Scans

On an appropriately structured rule and fixture directory, use the Semgrep CLI to verify `ruleid`/`ok` annotations:

~~~sh
# Illustrates running rule tests on a directory with matching YAML/fixtures.
# Verify syntax against the Semgrep version pinned for the project.
semgrep --test --config ./rules

# Normal scan to view findings; does not replace rule tests.
semgrep scan --config ./rules/python-flask-request-eval.yml \
  ./rules/python-flask-request-eval.py
~~~

A **successful test run** must genuinely parse the files and run the exact rules; 0 alerts due to ignored files or parser errors **is not a true negative**. Rule tests need **a known true-detection case** as a positive control, especially when changing engines or rule paths.

## 7. Feeding Back Into CodeQL Models

CodeQL builds a program analysis database and runs queries to find patterns, data flows, and control paths. For Java/Spring apps, the hard part often lies in **API/framework models**: request sources in annotations, SQL/HTTP wrappers, data-transforming helpers, and real sanitizers.

### 7.1. Model Areas Commonly Needing Improvement

| Model Type | Add When | Corresponding Tests |
| --- | --- | --- |
| **Source model** | Custom controller annotations or wrappers returning untrusted data are not yet treated as sources | Positives from new endpoints/wrappers |
| **Sink model** | Internal APIs executing SQL/commands/templates go unrecognized | Positives to new sinks; negatives for similarly named safe APIs |
| **Summary/propagation model** | A helper returns, stores, or forwards data yet analysis fails to connect the flow | Positives via helper; negatives for helpers not propagating dangerous input |
| **Sanitizer/guard model** | Handler proven to eliminate danger in specific sink context | Negatives when applied properly; positives when misused/different context |
| **Framework/version model** | Framework version alters APIs, annotations, or overloads | Fixtures per version and method signature |
| **Query result filtering** | A query generates duplicate result paths for the same root cause | Root-cause counting tests keeping full evidence |

**Never arbitrarily add a “sanitizer”** to silence alerts. For example, an HTML escape method matters only for certain HTML contexts; it does not make input safe for SQL concatenation. A flawed model can create **many false negatives** across the entire repository, harder to notice than a few prior FPs.

### 7.2. Controlled CodeQL Update Workflow

1. Verify active **CodeQL version, language, query pack, library/model pack**, and commit. API/extension features can vary across versions.
2. Create a minimal **program fixture** showing the verified TP, FP, or FN; check it into tests with labels and rationale.
3. Choose the right mechanism: edit QL queries, custom data-flow configs, library models/models-as-data, or configs matching your CodeQL version; do not assume one mechanism works across all languages.
4. Add models **with clear boundaries** on types, packages, signatures, source/sink sites, or helper flows.
5. Run query tests on fixtures and related regression tests, comparing expected/golden versus actual output.
6. Run on representative repositories or shadow-mode evaluation to measure new/lost findings, classifying TP/FP/FN and performance.
7. Get reviewed and release a new pack version; record changelog and rollback plan.

Illustrative diagram:

~~~text
verified finding
    |
    +-- regression program (vulnerable + safe)
    |
    +-- proposed model change (source/sink/summary/sanitizer)
    |
    +-- query test: expected versus actual
    |
    +-- shadow scan: representative repositories
    |
    +-- reviewed pack version + monitoring
~~~

For CodeQL test suites, `codeql test run` can be used in a properly configured query test directory/pack:

~~~sh
# Execute inside a prepared, authorized query test directory.
# Check CodeQL CLI/QL pack version, language, and .expected layout.
codeql test run ./test/java-sql-wrapper
~~~

`.expected` is the expected output per test harness; when query/model changes alter output, **never automatically overwrite expected with actual**. Inspect whether new outputs are TPs, FPs, FNs, duplicate paths, shifted locations, or extraction changes.

### 7.3. Example: Wrapper Preserving Query Parameterization

Consider a helper with a clear contract:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;

final class ParameterizedSqlRunner {
    private final JdbcTemplate jdbc;

    ParameterizedSqlRunner(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<Map<String, Object>> runByOwner(String owner) {
        return jdbc.queryForList(
                "SELECT id FROM orders WHERE owner = ?",
                owner);
    }
}
~~~

If a custom CodeQL query marks **all** untrusted data passed to `ParameterizedSqlRunner` as an injection sink, an alert at `runByOwner(owner)` can be an **FP for SQL injection** once you verify the helper always binds properly. The right fix may be **accurately modeling the overload and parameter-binding method**, rather than treating the entire `ParameterizedSqlRunner` class as a sanitizer for all risk classes.

Conversely, another helper concatenating SQL strings and calling a raw-SQL-text overload is **positive**. Both fixtures must go together to ensure the model never deletes valid alerts.

### 7.4. Distinguishing Missing Models from Missing Databases

If CodeQL fails to detect flows through the `order-controller` module, check whether the database actually contains that code. When **build/extraction omitted the module**, adding data-flow models for that module will not detect bugs **in unextracted code**.

Only once sources sit in the database, queries/packs ran, and data paths still go unmodeled are there grounds to focus on fixing sources/sinks/summaries. This is an essential boundary between **model quality** and **coverage of a single scan run**.

## 8. Structuring Regression Suites to Prevent Recurring FPs and FNs

Rule/model changes should have a concrete **verification agreement**, not merely “fixed FP.”

### 8.1. Positive, Negative, Edge Matrix

| ID | Scenario | Ground Truth per SQL Injection Contract | Regression Goal |
| --- | --- | --- | --- |
| P-01 | `@RequestParam` concatenated into SQL text | Positive | Retain direct TPs |
| P-02 | Input through `sql` variable then to `queryForList(sql)` | Positive | Test propagation via variables |
| P-03 | Input through `SqlBuilder.buildUnsafe` | Positive | Catch verified FNs through wrappers |
| P-04 | Input from in-scope custom annotation | Positive | Test expanded source models |
| N-01 | `queryForList("... = ?", owner)` | Negative | Do not falsely flag parameter binding |
| N-02 | Wrapper always binds parameters properly | Negative | Block FPs from overly broad sinks |
| N-03 | SQL text is constant, request data never reaches sink | Negative | Do not alert solely on sensitive API name |
| E-01 | Helper has both safe and unsafe branches | Depends on execution path | Test path sensitivity, record limits |
| E-02 | Critical module unextracted | Do not label negative | Fail coverage, fix build |
| E-03 | Input passed custom filter not proven safe | Needs investigation | Do not assign sanitizer by guesswork |

Cases in the table are **test specifications**, not proving any given tool catches P-03/P-04. If an engine/mode lacks support, record the gap and apply alternative checks or update the reviewed detection contract.

### 8.2. Learning from Results Without Overfitting Fixtures

To avoid overfitting, include:

- Cases renaming variables/formatting while preserving security semantics.
- Cases passing 1–2 helpers alongside closely matching safe/unsafe API overloads.
- Positive and negative cases using the same library/framework.
- Cases across multiple framework versions used by products.
- A **held-out evaluation set** or representative repositories beyond the code used when designing rules.
- Source–sink checks involving aliases, object fields, or callbacks if within the committed scope.

A fix passing only one new fixture while dropping an old TP or creating dozens of new FPs **is not ready for deployment**.

### 8.3. Classifying Test Harness Errors

| Symptom | Must Not Count As | Must Do |
| --- | --- | --- |
| Parser fails on fixture | TN | Log test failure; fix syntax or check language support |
| Test file excluded or wrong extension | Valid zero findings | Verify file/rule actually executed |
| CodeQL test database misses module | Immediate query FN | Fix extraction, then evaluate query |
| Golden result shifts due to line change | Immediate new TP/FP | Compare semantic locations, find change cause |
| Rule failed to load | 0% recall | Fix config and re-run positive controls |
| DAST test rejected by auth | FP of SAST finding | Verify permissions, build, and test conditions |

## 9. Measuring Before–After and Choosing Beneficial Changes

A good change must improve the **useful signal ratio** without creating dangerous blind spots. Counting “fewer alerts” alone is insufficient.

### 9.1. Benchmark Example with Ground Truth

Suppose an independent evaluation fixture suite holds 25 real bug cases and a fully labeled negative set. Illustrative results:

| Metric | Rule/Model R-17 | Rule/Model R-18 |
| --- | ---: | ---: |
| TP | 20 | 24 |
| FN | 5 | 1 |
| FP | 10 | 4 |
| Precision = TP/(TP+FP) | 66.7% | 85.7% |
| Recall = TP/(TP+FN) | 80.0% | 96.0% |
| Same set and counting convention | Yes | Yes |

Given unchanged labels and test cases, R-18 detects 4 more TPs, cuts 6 FPs, and leaves 1 FN. That indicates improvement **on this benchmark**. Never claim “R-18 detects 96% of all SQL injection bugs in the wild” if the test set does not represent other codebases and frameworks.

**Note:** adding new fixtures after finding FNs grows the test suite size. Fair quality comparison requires:

1. Running **both old and new versions on the same evaluation set**.
2. Fully recording rule/config, engine version, commit, parser/extraction, and counting units.
3. Separately reporting unexecuted or unlabeled cases; never forcing them into TN.
4. Inspecting changes per source/sink/framework group and priority, not just one average number.
5. Tracking **scan time, RAM, triage effort, and duplicate findings**.

### 9.2. Do Not Let Metrics Drive Wrong Suppressions

For example, rule R-19 excluding all calls through `SqlBuilder` might sharply drop FPs while also dropping many FNs that needed detection. Precision among remaining alerts may look cleaner while **recall and coverage decline**. Configuration decisions must weigh TP, FP, FN, coverage maps, and handling cost.

When FN counts in real repositories are unknown, report **verified counts** and statistical limits; never invent recall rates solely from scanner-emitted finding counts.

### 9.3. Operational Measurements Post-Release

- **Confirmed FPs per rule and code group**: where does the rule create heavy noise?
- **FNs discovered** via reviews/tests/incidents: are there new patterns missing sources/sinks?
- **Time-to-triage** and **time-to-fix**: did rule changes help developers respond faster?
- **Coverage gaps**: unsupported parsers/extractors, modules, frameworks, or methods.
- **Regression test status**: were any positive/negative/edge cases lost on engine/pack upgrades?
- **Performance**: runtime and resources on PRs versus full scans.
- **Suppression debt**: exceptions with rationale, owner, and expiration dates.

These are **detection quality governance** metrics, not replacements for application risk assessment.

## 10. What Role Do DAST and Manual Testing Play in the Feedback Loop?

When SAST flags a dangerous flow via an HTTP route, teams can use **DAST with ZAP** or integration tests to add evidence on the running app. Yet this must rest on **authorization**, scope, and environment cleanup plans.

### 10.1. Matching the Exact Code Revision to the App

A valid test requires:

- Same commit/build or a reliable mapping between source and deployed build.
- Authorized endpoints, methods, test accounts, and roles.
- Synthetic data, traffic limits, and rollback/cleanup plans.
- Sufficient request/response evidence with tokens/cookies/PII masked.
- Recorded feature flags, caches, tenants, permissions, and dependency states.

If ZAP **fails to reproduce** a finding, several hypotheses exist: endpoint out of scope, route blocked, differing inputs, bug specific to a role, missing environment dependency, or the SAST conclusion itself is wrong. **Verify the hypotheses**, rather than altering rules to hide alerts.

### 10.2. Some Bugs Should Not Wait for DAST to “Confirm Exploitation”

Flaws like hard-coded keys, fixed AES-GCM nonces, fast password hashing, or sensitive data entering backend logs **can be proven via code and configuration** without sending attack requests. A 0-finding DAST scan does not prove internal properties are safe.

Conversely, a runtime authorization test can uncover business flaws lacking matching SAST rules. If part of the root cause can be modeled for SAST recognition, file a **new rule request** with clear scope and positive/negative cases; never promise automatic detection of all authorization violations.

### 10.3. When Dynamic Tests Catch Issues Missed by SAST

1. Lock down dynamic evidence on synthetic data and an exact build.
2. Trace relevant code backward to pinpoint bug-causing conditions: source, sink, state, permissions, helpers.
3. Assess whether a **stable static signal** exists sufficient for detection.
4. If yes, build positive and negative fixtures, then expand Semgrep/CodeQL.
5. If no, document **alternative automated checks** (integration/security tests, DAST, manual review) instead of writing noisy FP-heavy rules.

## 11. CI/CD: Releasing Rule/Model Changes Under Control

Security rules and models are also **code needing tests and reviews**. A flawed `pattern-sanitizers` edit can erase detection capability while pipelines stay green; running scanners on application code alone is therefore insufficient.

### 11.1. Two Quality Gate Layers

| Layer | Checks | Rejection or Investigation Condition |
| --- | --- | --- |
| **Rule/model test gate** | Valid parser/YAML/QL; positive/negative/edge fixtures; expected vs. actual; test execution scope | Drops mandatory TP, adds FP violating spec, tests failed to run |
| **Application scan gate** | Scans exact commit, approved modules/languages, rule packs; new findings and coverage/errors | Scan fails, critical module missing, findings requiring action per policy |
| **Model performance gate** | Runtime/RAM, duplicate alert counts, FP triage on representative set | Excessive resource spike, large unreviewed output shifts |
| **Governance gate** | PR review, owner, changelog, suppressions, and exceptions | Missing evidence or authorized approval |

A **positive fixture** must generate an alert for a rule test to pass; scanning production app code can pass per policy when no severe findings remain. The two result types **cannot share “0 findings means success” logic**.

### 11.2. Illustrative Pipeline

~~~mermaid
flowchart TD
    A["PR modifying rule, query, or model"] --> B["Validate syntax, pack, language"]
    B --> C["Run unit tests: positive, negative, edge"]
    C --> D{"All mandatory cases pass?"}
    D -->|No| E["Block merge, inspect expected/actual and coverage"]
    D -->|Yes| F["Shadow scan on representative code"]
    F --> G["Compare with prior rule/model: TP/FP/FN, runtime, gaps"]
    G --> H{"Review, policy, and perf pass?"}
    H -->|No| I["Adjust rule/model or clarify scope"]
    I --> C
    H -->|Yes| J["Version pack + changelog + approval"]
    J --> K["Rollback-capable release; monitor CI"]
    K --> L["Collect new FPs/FNs and feed back"]
    L --> A
~~~

### 11.3. Change-Control Pseudocode

~~~text
baseline = approved_rule_pack_version()
candidate = proposed_rule_pack_version()
fixtures = independently_reviewed_test_cases()

assert validate_syntax(candidate)

old_result = run_rule_tests(baseline, fixtures)
new_result = run_rule_tests(candidate, fixtures)

if new_result.parser_failed or new_result.required_cases_not_executed:
    fail("RULE_TEST_INFRA_OR_COVERAGE_FAILED")
elif new_result.missing_required_positives:
    fail("REGRESSION_FALSE_NEGATIVE")
elif new_result.unexpected_alerts_on_verified_negatives:
    fail("REGRESSION_FALSE_POSITIVE")
else:
    run_shadow_scan_and_compare(baseline, candidate)
    request_review_of_finding_diff_and_runtime()

if approved_by_rule_owner_and_security_policy:
    publish_versioned_pack_with_changelog_and_rollback_reference()
~~~

This is **pseudocode**, not a directly runnable CI job. Real systems must check exit codes, artifact verification, timeouts, secret controls, and comparisons over the same codebase. Never allow an automatic “update expected” script to declare all regressions handled.

### 11.4. Testing Before Enabling Blocking

A safe rollout path for new rules:

1. **Offline tests** on labeled fixtures.
2. **Shadow/observe mode** on representative repositories; log findings without changing blocking policies yet.
3. **Review increased/decreased findings**, classifying TP/FP/FN and checking cost.
4. **Controlled scope expansion**, starting with services/teams with clear owners.
5. **Enable gating** for alert classes with fitting confidence and risk once evidence exists.
6. **Monitor and roll back** packs if severe detection losses or massive FP spikes emerge.

Upgrading Semgrep/CodeQL versions can alter parsers, engines, query libraries, or default models **even when YAML/QL rules stay unchanged**; re-run regression fixtures before rolling out.

## 12. Governing Suppressions, Exceptions, and Technical Debt

### 12.1. Three Distinct Decisions

| Decision | When Right? | What Never to Do |
| --- | --- | --- |
| **Fix rule/model** | FPs/FNs recur because model misrepresents API/framework | Disable entire rule without measuring coverage |
| **Suppress a verified FP finding** | Specific case does not violate rule contract, has evidence, and needs temporary noise cut | Suppress overly broad paths/folders without expiry |
| **Accept a real risk** | Verified issue temporarily/conditionally approved by risk owner | Relabel TP as FP to erase from metrics |

An exception should carry **minimal scope**, rationale, evidence, approver, expiration date, and review triggers (code, framework, rule version, or risk level changes). Prioritize model fixes when multiple false positives share the same root cause.

### 12.2. Avoid Destroying Signals with Fake “Sanitizers”

For example, a `cleanText` function merely trims whitespace and limits length. It **does not ensure** data is safe when placed into SQL text or `eval`. Adding `cleanText` to a sanitizer model because its name sounds trustworthy turns many dangerous paths into “no findings.”

To accept a sanitizer model, document:

- Exact API, input/output types, conditions, and target sinks.
- Actual protective mechanism per library contract.
- Positives still alerting when handling is insufficient.
- Negatives staying silent when handling is sufficiently safe.
- Contexts where the sanitizer **does not apply**.

If unprovable, keep verdict as **needs investigation** rather than updating models just to reduce alert counts.

### 12.3. Rule/Model Change Record

Each PR should include a summary:

~~~text
Rule/model change: R-17 -> R-18
Reason: confirmed FN through SqlBuilder wrapper
Evidence: VAL-SAST-042 (redacted)
Added positive: FN-WRAPPER-042
Added negative: N-BIND-PARAM-042
Test results: old/new compared on same labeled fixture set
Coverage: planned vs observed modules/languages checked
Operational impact: runtime, memory, finding diff reviewed
Reviewer: AppSec rule owner + application API owner
Rollback: R-17, with documented detection gap
Follow-up: reevaluate framework model when dependency version changes
~~~

Never copy full requests containing tokens or real data into PRs. Keep evidence access-controlled and link to safe locations.

## 13. Practice Scenarios

### Scenario A — FP from Parameterized SQL

A Java rule attaches SQL injection alerts to **all** `queryForList(...)` calls receiving request parameters. A developer presents:

~~~java
jdbc.queryForList("SELECT id FROM orders WHERE owner = ?", owner);
~~~

**Question:** is this an FP? How should it feed back into the rule/model?

**Suggestion:** if the API is indeed Spring `JdbcTemplate` and this overload binds parameters, this is an **FP for input concatenation into SQL**, once verified. Add a **negative fixture** for binding. Narrow the sink/overload or model the wrapper while keeping **positives** for concatenated queries. Never suppress all `queryForList` calls.

### Scenario B — FN from Custom Controller Annotation

The team confirms a Java endpoint receives untrusted input via an internal annotation `@TenantQueryParam` and passes it to an SQL-concatenating method. Current CodeQL queries do not treat parameters with this annotation as sources.

**Question:** where should this be fixed?

**Suggestion:** add a **positive regression** for the new path; if extraction includes the code, update the **source model** for the internal annotation within verified scope. Also test negatives with parameters not taking external input or with safe sinks. If code was not extracted, fix coverage first.

### Scenario C — ZAP Misses Bug Flagged by SAST

SAST shows `owner` data concatenated into SQL. ZAP tests the staging endpoint using a user lacking permission to call the route; results return only HTTP 403.

**Question:** can we label FP and disable the rule?

**Suggestion:** no. HTTP 403 only shows the test request was denied under those conditions. Check roles, builds, endpoints, code paths, and authorized DAST scope. Continue verification via code review/safe tests; never alter rules to hide unrefuted findings.

### Scenario D — Cut 40 FPs Yet Lost 3 TPs

A change adding a sanitizer model makes 40 old alerts vanish. The regression suite shows 3 positive fixtures involving functions calling only `trim()` also stopped alerting.

**Question:** should it merge?

**Suggestion:** not yet. `trim()` is not an SQL injection sanitizer. This signals an overly broad model creating **FNs**. Restore the positives, narrow or drop the invalid sanitizer; re-measure TP/FP/FN before deciding.

### Scenario E — Alert Count Dropped Yet Scan Scope Also Dropped

After a pipeline upgrade, finding counts fell by half. Yet logs show the `billing` module was not extracted by CodeQL due to a build timeout.

**Question:** can we report improved precision?

**Suggestion:** no. Results lack coverage; mark **COVERAGE_INCOMPLETE** or **SCAN_FAILED** and fix extraction. Precision requires verifying TP/FP on labeled sets; reduced counts may simply come from unanalyzed code.

### Scenario F — Golden Expected Auto-Updated After Upgrade

After changing CodeQL versions, 5 query test cases changed output. A script automatically overwrote `.expected` so the pipeline stayed green without review.

**Question:** is this valid?

**Suggestion:** no. Inspect actual/expected, check parser and model changes, classify lost TPs, added FPs, location shifts, or duplicate paths. Update golden files only once semantics are verified with a review decision.

### Scenario G — Dynamic Tests Find a Business Logic Flaw

An authorization test on staging reveals user A can view user B's orders. In source, there is no dangerous SQL string concatenation and SAST rules stay silent.

**Question:** is writing a new injection rule mandatory?

**Suggestion:** no. That is an **object-level access control** issue, not SQL injection. Find the root cause in controller/service/authorization, create integration/security regressions, and evaluate whether an effective static rule exists for that specific pattern. If no strong static signal exists, maintain dynamic/manual tests rather than building an FP-heavy rule.

## 14. Checklist for Feeding Back Into Rules and Models

### Before Making Changes

- [ ] Exact finding/validation ID, source commit, build, scanner, and rule/query versions.
- [ ] Verified evidence on source, sink, runtime conditions, sanitizers, and APIs/frameworks.
- [ ] Distinguished TP, FP, FN, needs investigation, coverage incomplete, and scan failed.
- [ ] Did not treat scanner findings or 0 DAST findings as sole ground truth.
- [ ] Identified owners for rules/models and affected application/components.

### When Updating Rules/Models

- [ ] Analyzed root cause across pattern, source, sink, propagation, sanitizer, parser, or extraction.
- [ ] Added positive regression fixtures for TP/FN; negative fixtures for FP.
- [ ] Sanitizer or wrapper models carry semantic evidence and specific sink context.
- [ ] Expanded models do not break other rules/call paths; edge cases and real libraries included.
- [ ] Ground truth was not altered simply because the scanner missed or to force green tests.
- [ ] Unautomatable gaps documented with compensating testing techniques.

### Before Releasing to CI/CD

- [ ] Rule syntax, fixtures, and CodeQL query/model tests actually ran without parse/extraction gaps.
- [ ] Compared old–new on the **same labeled set** with consistent counting units.
- [ ] Reviewed new FPs/FNs, duplicate findings, runtime/RAM, and observed scan scope.
- [ ] Every suppression/risk acceptance has scope, evidence, owner, and expiration.
- [ ] Changelog, version pinning, approvers, and rollback plan exist.
- [ ] Findings on product code triaged separately from rule unit test results.
- [ ] Evidence contains no keys/tokens or unnecessary sensitive data.
- [ ] Review schedule established when tools, frameworks, libraries, or query packs change.

## Key Takeaways

**Every reliable verification result should improve the next analysis run.** For **TPs**, fix code and retain a positive sample; for **FPs**, understand why the model was too broad and add negatives; for **FNs**, expand recognition of sources, sinks, or data flows with positive regressions; for **scan failures or coverage gaps**, fix setup and record uninspected areas. Semgrep, CodeQL, and DAST/ZAP supply distinct evidence layers that do not substitute for one another. A sound feedback loop has **independent ground truth, regression tests, before–after comparisons, reviews, and version governance** in CI/CD—rather than merely lowering alert counts to make pipelines look pretty.
