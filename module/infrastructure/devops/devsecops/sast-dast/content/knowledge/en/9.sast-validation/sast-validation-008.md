# Analyzing Root Causes of False Positives and False Negatives

## 1. Why Must SAST Scan Results Be Verified?

**SAST (Static Application Security Testing)** analyzes source code or intermediate program representations without executing the entire application. Tools like **Semgrep** and **CodeQL** detect code patterns, API calls, or data propagation paths that may lead to vulnerabilities. However, results depend on **rules, library/framework models, code scope, analysis configuration, and tool assumptions**.

An unverified security alert does not automatically mean an exploitable vulnerability exists. Likewise, a report with **zero alerts** does not prove code is safe. There are two core types of inaccuracies:

- **False positive (FP):** the tool reports a security issue, yet upon checking actual policies and context, that case does not suffer from the reported flaw.
- **False negative (FN):** a bug exists within the target scope yet the tool fails to report it.

In the **SAST Validation** chapter of the `DEVSECOPS_SAST_DAST` module, learners need to read findings, verify them through source code and behavior, handle false alerts, improve Semgrep/CodeQL coverage, and coordinate **DAST** (such as OWASP ZAP) alongside other tests in CI/CD.

**Learning objectives:** after this lesson, you can distinguish FP from FN and inconclusive states; analyze root causes by rule, data flow, and tool configuration; design positive/negative test suites; measure detection quality with explicit limits; and build remediation plans and regression tests before putting rules into quality gates.

## 2. Distinguishing Tool Outputs from Verified Ground Truth

### 2.1. Four-Case Matrix

Assuming the **target vulnerability class** and code scope are clearly defined, with independent conclusions from experts or reliable testing:

| Verified Reality | Tool **Alerts** | Tool **Does Not Alert** |
| --- | --- | --- |
| Bug exists within rule scope | **True positive (TP)** – accurate detection | **False negative (FN)** – missed bug |
| No bug within rule scope | **False positive (FP)** – false alert | **True negative (TN)** – rightly silent |

**Important note:** an uninspected line of code cannot automatically count as TN. An alert lacking sufficient evidence must not be rushed into FP or TP; use **needs investigation**. Establishing “ground truth” depends on the exact vulnerability class, configuration, code revision, and operating conditions.

### 2.2. Easily Confused Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **False positive** | Rule reports a bug that does not exist in the verified context | Reports SQL injection even though the app binds values via parameter binding |
| **False negative** | Bug exists yet is missed by the rule/configuration | HTTP data reaches concatenated SQL through an internal helper unmodeled by taint |
| **Not applicable** | Risk criterion does not apply in the verified scope | Snippet used only in tests, absent from the runtime artifact of the evaluated finding |
| **Accepted risk** | Real bug/risk accepted under control | Temporarily accepted due to business constraints, with owner, approver, and review date |
| **Duplicate** | Two alerts describe the same root cause on one code path | Two rules flag the same concatenated SQL block |
| **Tool failure / incomplete coverage** | Analysis failed to run or lacked coverage, preventing assessment | CodeQL failed to build a Java module, yet the dashboard still shows “0 alerts” |

**High severity** states potential impact, not proof of accuracy. **High confidence** also does not replace verification. A finding can be a TP with low impact because the route is hard to reach; an FN can be critical if involving public inputs and sensitive data.

## 3. SAST Detection Model: Source, Propagation, Sanitizer, Sink

To explain FP/FN root causes, understand what the tool searches for.

```mermaid
flowchart LR
    A["Source<br/>HTTP request, file, queue"] --> B["Propagation<br/>assignment, parameters, helper"]
    B --> C{"Control suitable<br/>for sink?"}
    C -->|"No"| D["Sensitive sink<br/>SQL, shell, file, HTTP client"]
    C -->|"Yes"| E["Data used safely<br/>in evaluated context"]
    D --> F["Does rule/data-flow recognize path?"]
    F -->|"Yes"| G["Finding → verify in practice"]
    F -->|"No"| H["Risk of false negative"]
    E -. "If rule misunderstands sanitizer" .-> I["Risk of false positive"]
```

| Component | Java/Spring Example | Conditions Leading to Inaccuracy |
| --- | --- | --- |
| **Source** | `@RequestParam`, `@RequestBody`, webhook, message queue | Modeling every variable as external input → FP; missing input-receiving wrappers → FN |
| **Propagation** | DTO mapper, Service call, helper return | Assuming data traverses an infeasible path → FP; losing tracking across files/functions → FN |
| **Sanitizer/control** | SQL parameter binding, URL/column allowlist, context-aware output encoding | Ignoring valid sanitizers → FP; mistaking `trim()`/regex for general sanitizers → FN |
| **Sink** | `EntityManager.createNativeQuery`, `Runtime.exec`, `Files.readString` | Treating every call as dangerous → FP; missing wrapper APIs or overloads → FN |
| **Framework/build** | Spring MVC, JPA, generated sources, Maven/Gradle modules | Wrong config assumptions or missing code paths → both FP and FN |

A function named `sanitize()` is not automatically safe for all purposes. For instance, **HTML encoding** targets HTML output, **parameter binding** targets SQL query values, and **object authorization** relies on identity and business relationships; these controls do not substitute for one another.

## 4. Why Do False Positives Occur?

### 4.1. Overly Broad Syntactic Rules

A rule matching every `createNativeQuery(...)` or `Runtime.exec(...)` can flag many places lacking untrusted data. A rule recognizing **sensitive call patterns** is a signal to review, not a conclusion of exploitability. If the message says “SQL injection occurred” instead of “check data reaching query,” it easily creates a false impression.

### 4.2. Ignoring Valid Controls

For example, user data passes to a query **via parameter binding**. If the taint model recognizes the source and query API yet ignores `setParameter(...)`, the result can be falsely flagged. Similarly, a URL selected from a server-side allowlist differs from an arbitrary user-supplied URL.

### 4.3. Infeasible Code Paths or Execution Conditions

Static analysis can be intentionally conservative: merging branches, runtime types, or dynamic dispatch to avoid misses. It may report a data path that cannot occur simultaneously in real execution. For instance, a Service rejected a role before calling Repository, yet the rule did not model that blocking condition. Prove via control flow and actual config; never assume every hard-to-reproduce path is an FP.

### 4.4. Misunderstanding Architecture and Frameworks

- Parameters come from internal constants yet variable names resemble client inputs.
- Framework performs escaping/binding at an appropriate API unmodeled by the rule.
- Custom validator genuinely guarantees needed constraints, yet the rule is unaware of it.
- Tool flags a dependency/API in test code or code not packaged in the evaluated deployment.
- A mock sink is used in unit tests specifically to test the rule or detection mechanism.

### 4.5. Duplicate Alerts and Stale Results

Two rules may report one root cause or re-report a fixed bug because results tie to an old commit. This is a **deduplication/staleness** issue requiring accurate classification before marking FP: an accurate alert on an old commit remains a historical TP. Always cross-check **commit, code location, scanner configuration, and build timestamp**.

## 5. Why Do Tools Miss Bugs (False Negatives)?

### 5.1. Unscanned Languages, Directories, or Modules

A monorepo contains Java and TypeScript yet only runs Java rules; a `backend/` folder sits in `exclude`; or CodeQL builds a database omitting a Maven/Gradle module. In that case, zero findings in the missing module is a **coverage gap**, insufficient to say the rule missed properly.

### 5.2. Undefined Sources/Sinks

For instance, HTTP data enters through a `RequestContext.userInput()` wrapper while the rule only considers `HttpServletRequest.getParameter(...)` as a source. Or code calls `DbHelper.rawSql(...)` instead of `EntityManager.createNativeQuery(...)`, leaving the sink unrecognized. Build or update models for internal abstractions once true semantics are understood.

### 5.3. Data Tracking Limitations

A rule matching only within a single expression misses values assigned to variables and passed through Controller → Service → Repository. Inter-method/inter-file tracking, aliasing, collections, interface dispatch, and reflection depend on the tool, rule, language, and analysis mode. For CodeQL, database/build quality and query libraries affect results; for Semgrep, taint analysis scope varies by configured capabilities/edition.

### 5.4. Overly Broad Sanitizer Models

If a rule treats `trim()`, `replace()`, or any regex as “cleaned,” it can **wrongly break** source → sink paths. A string with quotes stripped can still cause flaws depending on query type or encoding; even a format-accurate validator can be irrelevant to authorization. Likewise, an HTML-only protection must not act as an SQL sanitizer.

### 5.5. Ruleset Does Not Cover the Bug Class

Rule/query-based SAST will not automatically catch all vulnerabilities. **BOLA/IDOR**, cross-tenant actions, business conditions, multi-step state, and runtime-data flaws often need permission-based API/integration tests. If a ruleset contains only SQL injection rules while the app contains authorization flaws, 0 findings is a **risk coverage gap**, neither FP nor TP.

### 5.6. Configurations Dropping Signals

- Right rule disabled, severity filtered, or overly broad suppressions/comment ignores.
- Scanning the wrong branch or a commit differing from deployment.
- Analysis incomplete due to timeouts, extractor/build failures, or memory limits while pipeline still marks pass.
- Source/sink paths pass through generated code, libraries, or out-of-scope code without substitute models.
- Ruleset upgraded/downgraded changing behavior without updating expected results.

When discovering an FN, determine whether **the tool could not see the code**, **the rule lacked the target**, or **the rule had the target yet missed the data path**. Those three root causes have vastly different fixes.

## 6. Example 1: False Positive When Reading Safe SQL Code

Consider a Spring/JPA repository:

```java
@Repository
class StudentRepository {
    @PersistenceContext
    private EntityManager entityManager;

    @SuppressWarnings("unchecked")
    List<Student> findByEmail(String email) {
        return entityManager
            .createNativeQuery(
                "SELECT * FROM students WHERE email = ?1",
                Student.class)
            .setParameter(1, email)
            .getResultList();
    }
}
```

If a rule reports **SQL injection solely because `createNativeQuery` is used and `email` comes from a request**, this is an FP candidate. The `email` value enters the query via **parameter binding**, separating data from SQL structure in this API usage.

To verify:

1. Read the entire `createNativeQuery(...).setParameter(...)` chain and where the query is built.
2. Check **any value able to control SQL structure**: e.g., client-supplied column names, table names, or `ORDER BY` fragments remain dangerous if concatenated directly.
3. Confirm the value from Controller/Service actually goes to the **placeholder**, not concatenated inside a prior wrapper.
4. Check how the query executes in the active framework/driver; use integration tests if needed.
5. Mark **FP for the SQL injection class on that specific flow** only with sufficient evidence. This does not prove the endpoint has proper authorization or lacks other flaws.

### 6.1. Similar Counter-Example With Real Risk

```java
String sql = "SELECT * FROM students WHERE email = '" + email + "'";
return entityManager.createNativeQuery(sql, Student.class)
                    .getResultList();
```

Here, the value is concatenated into SQL **syntax**. `trim()` or length limits do not fix the root cause. Appropriate remedies are parameter binding; if dynamic SQL structure is required, use server-side allowlists for valid fields/tokens.

Key point: the same API name can appear in both safe and dangerous cases. **The source → transformation → sink context** determines triage.

## 7. Example 2: Missing a Dangerous Flow Across Spring Layers

Suppose the following code sits in **three separate files** in a practice project:

```java
// Controller
@RestController
class SearchController {
    private final SearchService service;

    SearchController(SearchService service) {
        this.service = service;
    }

    @GetMapping("/api/search")
    List<?> search(@RequestParam String q) {
        return service.find(q);
    }
}

// Service
@Service
class SearchService {
    private final RawSearchStore store;

    SearchService(RawSearchStore store) {
        this.store = store;
    }

    List<?> find(String q) {
        String keyword = q.trim();  // Not an SQL sanitizer
        return store.lookup(keyword);
    }
}

// Repository-like wrapper
@Repository
class RawSearchStore {
    @PersistenceContext
    private EntityManager em;

    List<?> lookup(String keyword) {
        String statement =
            "SELECT * FROM materials WHERE title = '" + keyword + "'";
        return em.createNativeQuery(statement).getResultList();
    }
}
```

A syntactic rule matching only direct `createNativeQuery($A + $B)` expressions will **miss** this snippet: string concatenation occurs in the `statement` assignment, while the sink receives a variable. A single-method taint rule may also fail to follow the Controller source to the Repository. An inter-method SQL injection query **can** catch this path, yet only when config, models, and the analysis database support those APIs.

Data path to compare against tool detections:

```text
SearchController.search(q)              [SOURCE: HTTP @RequestParam]
  └─ SearchService.find(q)               [parameter passing]
      └─ keyword = q.trim()              [transformed yet still untrusted]
          └─ RawSearchStore.lookup(keyword)
              └─ statement = prefix + keyword + suffix
                  └─ em.createNativeQuery(statement) [SINK]
```

### 7.1. Pinpointing FN Root Causes

- **Rule lacks data-flow logic:** add tracing rules or matching queries; consider syntactic review rules at SQL concatenation sites.
- **Unrecognized source:** inspect `@RequestParam` or framework wrappers in the model.
- **Unrecognized sink:** inspect `createNativeQuery` overloads and internal DB wrappers.
- **Cannot cross methods/files:** inspect cross-file analysis capabilities and tool version/config limits; add tests where static analysis cannot reach.
- **Code omitted from scan:** fix scan scope, builds, and indexing before tuning rules.
- **Erroneous suppression:** remove overly broad suppressions, document rationale, and check reproduction cases.

Do not assume FNs are solved simply by raising severity or enabling all rules; fix the exact **break point in the detection path**.

## 8. Reliable Triage Workflow for False Positives

| Step | Action | Required Evidence |
| --- | --- | --- |
| 1. Freeze context | Record commit, scanner/rule version, build target, path, and finding ID | Same result can be reproduced |
| 2. Understand hypothesis | Read message, rule/query, CWE, source/sink, and assumptions | Know what the tool tries to prove |
| 3. Trace code | Open callers, intermediate variables, branches, controls, and sink assembly | Concrete code path, not just highlighted line |
| 4. Check environment | Is module built/deployed, are route/role reachable? | Verified scope |
| 5. Check defenses | Parameter binding, allowlists, permission checks, safe parsers, or API usage | Technical reason eliminating risk |
| 6. Conditional conclusion | TP / FP / duplicate / not applicable / needs investigation | Classification, rationale, and reviewer |
| 7. Maintain outcome | Write rule tests or code regression tests | Prevent repeating same false alert on rule upgrades |

### 8.1. When Must You Not Rush to Mark FP?

- Solely because the vulnerability could not be reproduced with a single DAST payload.
- Solely because input undergoes length or format validation.
- Solely because a function is named `sanitize` or data was escaped in another context.
- Solely because the code belongs to an “internal” system; data sources can still come from other tenants, queues, or low-privileged users.
- Solely because the finding has low severity, sits in legacy code, or the team lacks time to fix.

If risk is real yet hard to exploit, describe **impact and exploit conditions**. If the organization chooses to accept it, use **risk accepted** with approver and expiration; never mark FP to clean up dashboards.

### 8.2. Template for Documenting an FP

```yaml
finding_id: "SAST-QUERY-014"
classification: "false_positive"
commit: "example-commit-under-review"
tool: "static-scanner"
rule_id: "java.sql-injection"
code_location: "StudentRepository.findByEmail"
claim: "user-controlled data reaches SQL execution"
evidence:
  query: "SELECT ... WHERE email = ?1"
  binding: "setParameter(1, email)"
  reviewed_path: "Controller -> Service -> Repository"
reason: "Data value is bound as query parameter; no SQL structure from input"
reviewer: "security-reviewer"
reviewed_at: "YYYY-MM-DD"
revisit_when: "query construction or framework binding changes"
```

This is an **illustrative template**, not a real finding record. Do not store token values, personal data, or sensitive production info in reports; paths and SQL snippets should be sanitized per policy.

## 9. Workflow to Find and Verify False Negatives

Finding FNs is harder than FPs because **there is no alert to start from**. Proactively identify known bugs, high-risk flows, or changes that rules ought to detect.

### 9.1. Creating Purposeful Test Cases

1. Pick a clear **risk category**: SQL injection, command injection, SSRF, path traversal, XSS, or a specific configuration rule.
2. Create **positive cases** containing intentionally buggy code in an isolated practice repository, never deployed to real users.
3. Create **negative cases** syntactically similar yet properly controlled; e.g., dangerous SQL concat versus parameter binding.
4. Run the exact tool version, ruleset, build mode, and scope intended for CI.
5. Compare labeled locations against alerted ones; inspect labeled bugs that produced no alert.
6. Improve rules/models/configs, add tests for each missed case, and re-run both positive and negative cases.

Tests should cover variants **same method, cross-method, through interfaces/wrappers, nullables, branches, collections, DTO mappers, and library methods** per language needs. Never treat a single sample as proof a scanner covers every risk.

### 9.2. Cross-Checking with Behavioral Testing

**DAST** or API/integration testing can provide evidence of a running bug missed by SAST. Within `DEVSECOPS_SAST_DAST`, ZAP can be used on an **approved** staging environment with sample accounts/data and a defined target scope.

For example: API tests with learners A and B show A can read B's grade record. If SAST reported no authorization flaw, this is a **test-confirmed security vulnerability**, yet only counts as an FN of a **specific rule** when that rule was designed to catch that bug class in that exact scope. If SAST rules do not support record-level permission logic, log **coverage gap / additional security tests needed**, rather than mislabeling a rule meant strictly for SQL injection.

Conversely, ZAP finding nothing **does not prove SAST wrong**: the crawler may lack authentication, lack roles, miss code branches, or fail to trigger bug conditions. SAST and DAST have different coverages; trace across source, sink, deployed version, and test cases before concluding.

## 10. Designing Tests for Semgrep Rules

Example **syntax-based** rule aiming to flag string concatenation expressions passed directly to `createNativeQuery`:

```yaml
# rules/java-inline-sql.yml
rules:
  - id: java.inline-sql-concat
    languages: [java]
    severity: WARNING
    message: "Review dynamic SQL concatenation for untrusted input."
    metadata:
      category: security
      cwe: "CWE-89"
    pattern: $EM.createNativeQuery($A + $B)
```

Illustrative syntax test fixture:

```java
class QueryExamples {
    void unsafe(EntityManager em, String name) {
        // ruleid: java.inline-sql-concat
        em.createNativeQuery("SELECT * FROM students WHERE name = '" + name + "'");
    }

    void bound(EntityManager em, String name) {
        // ok: java.inline-sql-concat
        em.createNativeQuery("SELECT * FROM students WHERE name = ?1")
          .setParameter(1, name);
    }

    void indirect(EntityManager em, String name) {
        String query = "SELECT * FROM students WHERE name = '" + name + "'";
        // INTENTIONAL LIMITATION: inline rule may miss this case.
        em.createNativeQuery(query);
    }
}
```

This is a narrow illustrative rule. It does not model source → sink paths, does not assess trustworthiness of `name`, and **may flag constant concatenations too**, so it should not be deployed as a complete vulnerability-confirming rule. Run rule test suites on your actual CLI/version, add positive/negative cases, and expand into taint analysis or suitable queries/data-flow. For overloaded APIs, also test argument variants and method chaining.

Example test run with Semgrep installed and files in a standalone test suite:

```bash
# Use rules/test files in the practice repository.
semgrep scan --config rules/java-inline-sql.yml --json .

# Semgrep CLI provides a rule testing mechanism; verify command syntax
# against your installed version, for example:
semgrep test --config rules/
```

Do not automatically treat **passing rule tests** as certification that the scanner has zero FNs outside the sample set. Tests evaluate only the designed scenarios. Align rule names, descriptions, and confidence levels with real detection capability.

### 10.1. When Transitioning to Taint Rules

Separately define:

- **Source:** genuinely untrusted HTTP requests, file uploads, webhooks, or queues.
- **Sink:** unbound SQL calls, command execution, file paths, HTTP clients, or DOM sinks per bug class.
- **Propagation:** assignments, getters, mappers, helpers, services, and repositories handleable by the tool mode.
- **Sanitizer:** controls **matching the sink context** with exact application conditions.
- **Test:** at least one multi-layer positive case, one negative case with binding/allowlist, and one anti-accidental-taint-break case.

Never declare `String.trim()`, `toLowerCase()`, or generic validators as sanitizers for all data sources. When using Semgrep taint mode, cross-file and library tracking depends on configuration/version; verify using actual tests and target repo outputs.

## 11. Checking CodeQL Limits Before Concluding FN

CodeQL analyzes data extracted into a **CodeQL database** for supported languages. For Java/Spring, outcomes also depend on Maven/Gradle builds, source roots, generated code, and executed query suites. A report lacking a data path is meaningful only if the corresponding code and risk path **lay within the analysis scope**.

| Checkpoint | Symptom | Action |
| --- | --- | --- |
| Database/extractor | Missing modules, generated sources, or needed annotation processing | Check build/extraction logs and catalog of code included in database |
| Query suite | Queries for target bug class not enabled | Select targeted suite/queries, record version, and test with positive cases |
| Source model | Wrapper receiving HTTP input unrecognized | Add/adjust source models per actual APIs |
| Sink model | Custom database/HTTP client wrapper unrecognized | Add fitting sinks, test with labeled data paths |
| Library/framework model | Data flow breaks across ORM/helper/mapper | Inspect semantics, model extensibility, and tool limits |
| Sanitizer/barrier | Data deemed safe prematurely | Verify sanitizer constraints, conditions, and per-branch paths |
| Displayed results | SARIF/uploads filtered or suppressed | Compare raw analysis output with dashboard; inspect exclusion configs |

Default and extended security queries provide differing coverages; adding query packs can increase findings and require triage. **Never fix a verified FN by disabling rules or hardcoding exceptions.** Tune models, rules, or add tests to restore detection.

## 12. Measuring Detection Quality Using Labeled Datasets

When a team holds an independently verified case set, the following metrics apply:

\[
\text{Precision} = \frac{TP}{TP+FP}
\qquad
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
\text{Specificity} = \frac{TN}{TN+FP}
\qquad
\text{F1} = \frac{2 \times \text{Precision} \times \text{Recall}}{\text{Precision}+\text{Recall}}
\]

**Hypothetical example:** testing a rule on 20 independently labeled cases:

| Ground Truth in Test Set | Alerted | Silent | Total |
| --- | ---: | ---: | ---: |
| Buggy | TP = 7 | FN = 2 | 9 |
| Bug-free | FP = 3 | TN = 8 | 11 |
| **Total** | 10 | 10 | 20 |

Hence:

- **Precision = 7 / (7 + 3) = 70%**: out of 10 alerts, 7 are accurate per labels.
- **Recall = 7 / (7 + 2) ≈ 77.8%**: the tool found 7 of 9 labeled buggy cases.
- **Specificity = 8 / (8 + 3) ≈ 72.7%**: the tool stayed silent on 8 of 11 safe cases.
- **F1 ≈ 73.7%** is the harmonic mean of precision and recall for this test set.

These figures **are not measured performance of Semgrep or CodeQL**, only sample calculations. A test set of a few dozen cases may not represent production code, frameworks, complexity, vulnerability distribution, or real bug rates. If the labeled set has not verified **silent cases**, recall or TN cannot be reliably calculated.

### 12.1. Supporting Operational Metrics

| Metric | How Measured | Used to Decide |
| --- | --- | --- |
| **Validation rate** | Triaged findings / findings needing triage | Does the team have capacity to review outputs? |
| **FP rate per rule** | Verified FPs / verified findings of rule | Which noisy rules need model tuning? |
| **Missed-case count** | Ground-truth positive cases missed by rule | Which sources/sinks/coverage need fixing? |
| **Language/module coverage** | Successfully analyzed modules / in-scope modules | Are build/exclude errors causing incomplete results? |
| **Time to triage** | Time from alert to evidence-backed decision | Do rules slow PRs/remediation? |
| **Regression stability** | Test cases remaining accurate across rule/tool upgrades | Did upgrades introduce new FPs or FNs? |

Never optimize solely for precision by disabling all hard-to-verify rules: doing so can severely drop recall and high-risk detection. Choose a balance point based on danger, investigation cost, and product requirements.

## 13. Combining SAST, DAST, and Manual Testing During Verification

| Issue Type | How SAST Helps | How DAST/Behavioral Tests Help | Must Not Conclude |
| --- | --- | --- | --- |
| SQL injection | Traces input → query, checks binding | Integration tests on sample data, observing errors and query outputs in staging | No SQL error response means no injection |
| XSS | Finds data reaching HTML/DOM sinks | Observes data rendered in exact context | `HttpOnly` eliminates XSS risk entirely |
| SSRF | Traces untrusted URLs to HTTP clients | Tests against controlled targets in authorized environments | Inability to reach external services means code flow is safe |
| BOLA/IDOR | Scans missing permission checks, identity sources | Uses A/B accounts, checks each other's objects | Being logged in means authorization is right |
| Command injection | Finds data reaching shell/process APIs | Tests with safe sample inputs and observes handling | Input lacking metacharacters in one test guarantees safety |
| Worker/queue | Analyzes consumers, parsers, sinks | Sample event integration tests or system tests | ZAP spider covers non-HTTP code |

**Run runtime tests strictly against authorized targets**, preferring staging, synthetic data, and test accounts. When HTTP outputs are needed for verification, save requests/responses with tokens and sensitive data redacted; one unsuccessful probe is insufficient to classify FP without proving the execution path and conditions.

## 14. Handling FP/FN in CI/CD and Managing Exceptions

### 14.1. Response Workflow by Category

```mermaid
flowchart TD
    A["SAST scan on exact commit"] --> B{"Full scope and successful?"}
    B -->|"No"| C["Coverage incomplete → fix config/build"]
    B -->|"Yes"| D["Triage new findings and regression tests"]
    D --> E{"Evidence of vulnerability?"}
    E -->|"Yes"| F["TP → fix code, retest"]
    E -->|"No"| G["FP/duplicate/not applicable → document rationale"]
    E -->|"Insufficient"| H["Needs investigation → assign evidence gathering"]
    D --> I["Compare against labeled positive cases"]
    I --> J{"Any positive cases missed?"}
    J -->|"Yes"| K["FN → fix rule/model/coverage, add test"]
    J -->|"No"| L["Track coverage and upgrades"]
```

### 14.2. Principles for Implementing Quality Gates

| Stage | Action | Objective |
| --- | --- | --- |
| **Before enabling gate** | Run baseline, verify sample findings, test FP/FN on labeled set | Understand risk and noise cost |
| **Pull request** | Scan rules matching language/framework; prioritize high-confidence new bugs | Fast feedback and early fixes |
| **Main / scheduled build** | Scan broader rulesets, audit coverage, detect result shifts post-upgrades | Find gaps and security debt |
| **After tuning rules** | Run positive/negative rule tests and rescan representative modules | Avoid fixing FPs by creating new FNs |
| **After fixing code bugs** | Unit/integration/security tests and context-matching SAST/DAST | Confirm root cause was remediated |

When a finding is verified as FP, prioritize **fixing the exact rule/model or classification logic** first. If suppression is needed, scope it to the specific finding/code path, recording rationale, approver, and re-verification deadline. Directory-wide or rule-wide suppressions can hide real FNs. For accepted real risks, use a dedicated **risk acceptance** workflow.

When discovering an FN, create a **regression test missed by the scanner** before fixing, then verify the updated rule catches that case **without falsely flagging safe cases**. If an FN stems from build or scan scope, pipelines must report **scan incomplete/failed** visibly, never merging it into “zero findings.”

### 14.3. Minimum Information for a Rule Improvement Ticket

```yaml
case_id: "SAST-RULE-IMPROVEMENT-027"
scanner: "semgrep-or-codeql"
language: "java"
rule_or_query_id: "example-rule-id"
tool_version: "record-actual-version"
ruleset_version: "record-actual-version"
commit: "commit-under-test"
classification: "false_negative"
expected:
  vulnerability: "SQL injection via request input"
  source: "SearchController.search(q)"
  sink: "EntityManager.createNativeQuery(statement)"
observed: "No finding in analyzed module"
root_cause: "Rule only matched direct string concatenation at sink"
fix:
  action: "Add data-flow coverage or supplementary rule"
  regression_tests: ["cross-method-positive", "parameter-bound-negative"]
owner: "security-tooling-team"
retest: "pending"
```

These fields are examples; for FP, replace `classification`, `observed`, and `root_cause` with matching evidence. Never place personal data, cookies, secrets, or unsanitized production payloads in tickets.

## 15. Comprehensive Practice: Investigating Two Contradictory Outcomes

**Context:** a Java/Spring submission management app runs Semgrep on PRs and CodeQL on main builds. On staging, the team has authorization to run API tests with two sample student accounts and a dedicated database. The build comprises Controller, Service, and Repository.

**Scenario A:** scanner alerts SQL injection at a `createNativeQuery(...)`, yet code uses placeholder `?1` and `setParameter(1, input)`.

**Scenario B:** search feature uses `@RequestParam q`, calls helper `SqlFragmentMaker.compose(q)`, then passes the string into `createNativeQuery(statement)`. Neither scanner alerts.

Build an investigation table:

| Item | Scenario A | Scenario B |
| --- | --- | --- |
| Initial assessment | **Suspected FP**, check how query is fully constructed | **Suspected FN**, prove untrusted data path reaches SQL |
| Must read | Entire query, substituted variables, wrappers before bind | Controller, Service, helper, SQL string, and sink |
| Decisive evidence | All external values properly bound; no SQL structure concatenated from input | Client input constructs SQL syntax fragment; no appropriate control |
| Possible rule cause | Only detects API call, misunderstands parameter binding | Does not model `SqlFragmentMaker` or cannot trace across methods |
| Code action | If verified safe, no need to rewrite query just to silence alert | Fix with context-appropriate parameter binding/allowlist |
| Scanner action | Improve sanitizer/sink model, negative tests, record reasoned FP | Add source/sink/propagation, positive tests, and re-scan |
| Additional testing | Test valid special inputs to confirm query returns accurately | Test valid special inputs, compare before/after fix and access controls |

### Self-Assessment Questions

1. If there is no alert yet the app has an authorization flaw confirmed by A/B tests, is that always an FN of the SQL injection rule? **No.** Call it an FN only if a rule/check is expected to detect that exact bug class within scope; otherwise it is a coverage gap.
2. If a finding appeared only on an old commit and is fixed on the new commit, should it be called FP? **No.** Distinguish time-accurate findings, fixed status, and stale scan data.
3. If the scanner ignores `generated/**` and the bug sits in a packaged generated file, fix rules first or check scope? **Check scope and generation/packaging mechanics first**, then assess whether the code needs analysis or substitute models.
4. If increasing coverage raises false alerts, should all new rules be turned off? **No.** Assess risk, precision/recall on labeled sets, prioritize high-value rules, and improve models.
5. If Semgrep/CodeQL misses a bug across a wrapper, can ZAP verify it? **Possibly**, if the bug manifests over HTTP, meets conditions, and is authorized for testing; non-HTTP worker flows need corresponding tests.

## 16. Checklist Before Publishing a SAST Validation Conclusion

- [ ] Identified the exact **vulnerability class** the rule targets and expected scope.
- [ ] Recorded commit, module, language, framework, tool/ruleset versions, and successful scan logs.
- [ ] Read code, source, sink, transformations, and controls in context; never just one alerted line.
- [ ] Silent cases are not mislabeled TN without ground truth.
- [ ] FPs include technical evidence (safe API, proper binding/allowlist, infeasible path...) and verifier.
- [ ] FNs have reproducible positive cases and identified root causes: missing scope, source, sink, propagation, wrong sanitizer, or unsupported rule.
- [ ] Tested source–sink variants across helpers, DTOs, multiple methods, and related libraries.
- [ ] New/updated rules have positive/negative tests; suppressions and exceptions include rationale and expiration.
- [ ] Precision/recall metrics are computed on labeled sets with representativeness/limits stated.
- [ ] DAST/API/integration tests use staging, test accounts, and authorized targets; no sensitive data leaked in evidence.
- [ ] CI/CD distinguishes “scan complete, 0 findings” from “scan incomplete/failed.”
- [ ] Post-fix, re-checked both code bugs and rule behavior so no new FNs/FPs arise.

**Key point:** Analyzing root causes of false positives and false negatives requires understanding the rule's **detection hypothesis** and the **actual data path**. False positives often tie to overly broad rules, ignorance of controls, or runtime conditions; false negatives often tie to missing scope, insufficient models, and tracking limits. Semgrep/CodeQL supply static signals; labeled test cases, code review, and fitting DAST/API tests turn those signals into evidence-backed conclusions and progressively elevate CI/CD verification quality.
