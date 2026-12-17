# Distinguishing Code Quality Configuration from Security Configuration

## 1. Why Distinguish Them During SAST Setup?

In the **SAST Setup** chapter of the **DEVSECOPS_SAST_DAST** module, a key responsibility is deciding **what the tool must look for, how to report it, and which results are allowed to block code changes**. A scanning system can identify hard-to-maintain code, unused variables, overly long functions, potential runtime bugs, unsafe SQL queries, or authorization flaws. These findings appear together in code inspection interfaces, yet they **do not necessarily represent the same type of risk**.

**Code quality configuration** generally focuses on correctness, readability, consistency, maintainability, and performance. **Security configuration** expresses hypotheses or control requirements concerning exploitability, data compromise, privilege escalation, or system impact. A rule can serve both aims, yet how findings are **classified, prioritized, verified, and used to block pipelines** must follow what the finding means rather than the tool's name.

For example: a rule flagging *functions longer than 80 lines* aims to reduce complexity and maintenance burden. A rule flagging *HTTP input concatenated into an executed SQL string* targets SQL Injection risk. If a team applies one blanket threshold—"fail on any alert"—to both, a minor formatting issue can stall a security patch, while critical security alerts can drown inside thousands of style warnings.

Upon completing this lesson, learners will be able to:

- Distinguish the **control objectives** of code quality rules and security rules, including overlapping cases.
- Design **Semgrep** configs/rules and organize **CodeQL** query groups by goal, scope, and result handling.
- Separate **technical rule severity, finding confidence, and actual product risk** for product assets.
- Design appropriate **quality gates** and **security gates** for pull requests, main branches, and staging environments, complete with baselines and false-positive workflows.
- Construct remediation evidence and supplementary verification with **DAST/OWASP ZAP** when inspecting running application behavior.

## 2. Comparing Objectives, Rules, and Evaluation

| Dimension | Code quality configuration | Security configuration |
|---|---|---|
| Primary objective | Reduce bugs, improve readability, maintainability, consistency, and reliability | Reduce chance of exploitable vulnerabilities, data leaks, privilege bypass, unintended execution |
| Example question | Is there hard-to-maintain, redundant, or convention-violating code? | Can untrusted input reach a dangerous sink? Is there a path bypassing authorization? |
| Typical rules | Unused variables, duplicate code, excessive complexity, inconsistent types | SQL Injection, XSS, command injection, hard-coded secrets, weak crypto, missing access control |
| Detection methods | Linters, formatters, type checkers, static analyzers, complexity metrics | Pattern/AST/taint/data-flow SAST; plus secret scanning, review, and dynamic tests as appropriate |
| What to inspect | Code location, rule, impact on modification or software behavior | Location, source–sink/path, conditions, asset, exploitability, and impact evidence |
| Primary owner | Developer, reviewer, tech lead | Developer collaborating with AppSec/security reviewer and service owner |
| Prioritization | Impact on build, tech debt, complexity, codebase standards | Severity, confidence, exposure, affected data, and business impact |
| Verification | Lint/type checks, unit tests, regression tests, code review | Path review, code verification, targeted tests, DAST/API tests, and runtime config checks |
| Release gating | Project-defined lint/test/coverage thresholds | Gate by verified risk, mandatory controls, and approved exceptions |

**The boundary is not absolute.** A `no-eval` rule in a linter can act both as a coding convention and as mitigation against code injection. A type-casting bug or resource management flaw can also turn into a vulnerability depending on context. Conversely, not every alert tagged "security" by a tool is an exploitable vulnerability: a public endpoint intentionally configured by design may trigger an alert requiring verification before classification.

The most valuable distinction is that **security questions must be answered with evidence of threat/impact**, rather than relying solely on code appearance or alert counts.

## 3. Understanding Tool Layers in a Pipeline

Many teams use the term "SAST" for every tool run against code. Identify the distinct inspection layers so results are not conflated inaccurately.

| Inspection layer | Input | Example issue types | What NOT to infer |
|---|---|---|---|
| **Formatter/linter** | Source text/AST, style rules | Whitespace, unused imports, convention-breaking structures | Passing lint means code is secure |
| **Type checker** | Source, type definitions | Type mismatches, incompatible parameters | Zero type errors means zero logic vulnerabilities |
| **Static quality analyzer** | Source/bytecode, structural metrics | Code smells, duplicates, cyclomatic complexity, some bugs | Every alert is a security issue |
| **Security SAST** | Source/bytecode, source–sink, security rules | Injection, command execution, leaked secrets in code, dangerous APIs | Every path was scanned or verified exploitable |
| **SCA** | SBOM, dependency manifests/lockfiles | Dependencies with published vulnerabilities | SCA replaces source-code logic analysis |
| **Secret scanning** | Source, commit history, artifacts per config | Tokens/keys committed into repository | Every secret was found or already revoked |
| **DAST** | Running app/API and responses | Risky HTTP behavior, misconfigurations, some injection classes | DAST sees all code and unexecuted branches |

**Semgrep** can be configured to inspect code structure and risky flows depending on ruleset/mode; **CodeQL** supports queries over structure and semantic relationships in supported languages. Tool names alone do not classify a result as **quality** or **security**. Evaluate from the **purpose, detection condition, and avoided impact** of each individual rule/query.

## 4. Cataloging Rules by Objective

Before running scans, teams should maintain a version-controlled catalog of active rules or query packs. Core fields:

| Field | Meaning | Illustrative example |
|---|---|---|
| `rule_id` | Stable ID, avoiding generic labels | `quality-console-log`, `security-untrusted-sql` |
| `category` | Detection goal | `quality`, `security`, `both` |
| `language/framework` | Supported code area | JavaScript/Node.js, Java/Spring, Python/Django |
| `asset/sink` | Resource or operation potentially affected | Customer table, OS command, HTTP response |
| `source/condition` | Condition triggering alert | HTTP input entering string-built query |
| `severity` | Rule/tool-assigned severity | `WARNING`, `ERROR`, or tool-specific levels |
| `confidence` | Certainty of the detection hypothesis | High/medium/low if evaluation criteria exist |
| `policy_action` | How pipeline reacts | Notify, require triage, block after verification |
| `owner/reviewer` | Rule maintainer and alert handler | Tech lead, AppSec, module owner |
| `tests/version` | Positive/negative samples and rule version | `rules/security.yml` + test fixture suite |

Do not reuse the same `rule_id` for two rules with different objectives, or alter a rule's meaning without reviewing baseline impact. When a rule benefits both quality and security, designate a **primary objective** and define gate routing to avoid **double-counting it as two distinct vulnerabilities**.

### 4.1. Root-Cause-Based Classification Example

Suppose a repository contains these snippets:

```js
function listProducts(products) {
  const unusedCounter = 0;
  console.log('Listing products');
  return products.map((item) => item.name);
}

async function getUser(req, db) {
  const id = req.query.id;
  const sql = `SELECT id, email FROM users WHERE id = ${id}`;
  return db.query(sql);
}
```

`unusedCounter` is a **quality** alert candidate because the variable is unused, hurting readability or signaling dead code. `console.log('Listing products')` is normally a logging convention issue, though if actual logs emit **tokens, cookies, or personal data**, it can become a **security/privacy** issue. In `getUser`, `req.query.id` participates in constructing SQL syntax; this is an **SQL Injection** hypothesis requiring verification and remediation via **parameterization**, alongside verifying permission to read user emails.

Never say "because the code has backticks, it is definitely SQL Injection." Conclusions depend on whether data can alter SQL syntax, driver behavior, data types, and constraints along the path.

## 5. Semgrep Configuration Example: Code Quality Rule

**Semgrep** uses syntactic patterns to find constructs in supported languages. A simple JavaScript quality rule can warn against calling `console.log(...)` in application code when the team standardizes on structured logging in production:

```yaml
rules:
  - id: quality-avoid-console-log
    languages: [javascript]
    severity: WARNING
    message: Use the structured logger instead of console.log in application code.
    pattern: console.log(...)
```

**Applicability conditions:** the rule targets *quality/operability*, not proving a vulnerability. Scope must be configured to avoid sample code, test fixtures, and internal tools where `console.log` is permitted by policy. New alerts can be evaluated in pull requests, guiding developers to the standardized logging API while avoiding release blocks from intentionally out-of-scope code.

Illustrative command when the CLI is installed and the rule is saved at `rules/quality.yml`:

```bash
semgrep scan --config rules/quality.yml --json --output quality-report.json .
```

The JSON file is **evidence of which structures the rule matched**, not proof that code satisfies every quality requirement. Formatters, type checkers, test coverage, and other code-smell analyzers can run in parallel; Semgrep does not necessarily replace those specialized tools.

## 6. Semgrep Configuration Example: Security-Targeted Rule

A **security** rule must attach to a specific threat hypothesis. For instance, calling `eval(...)` with untrusted input is suspicious because `eval` can execute content as JavaScript code. To start reviewing, you can use a structural rule:

```yaml
rules:
  - id: security-review-eval
    languages: [javascript]
    severity: ERROR
    message: Inspect data sources entering eval and eliminate untrusted code execution paths.
    pattern: eval(...)
```

The difference from Section 5 lies in **goal and triage workflow**: `eval(...)` carries risk of unintended code execution, yet the simple rule only spots the call. If the argument is a constant expression, risk differs from when the argument comes from `req.body`. The rule may also miss aliases or other dynamic execution forms. Do not mark every such alert as an **exploitable vulnerability** simply because `severity: ERROR`.

Illustrative command (when the rule is stored at `rules/security.yml`):

```bash
semgrep scan --config rules/security.yml --json --output security-report.json .
```

### 6.1. From Syntactic Patterns to Untrusted Data

When verifying whether input flows from **source** to **sink**, data-flow/taint analysis can be configured if supported by the tool and language. General concept:

```text
Source:      req.query, req.body, HTTP headers, or external data
Propagation: variable assignment, string concatenation, function calls, return values
Sink:        dynamically built SQL, OS command calls, unsafe HTML rendering
Sanitizer:   controls suited to the exact sink and usage context
Output:      source → sink paths worth verifying
```

A **taint path** prioritizes triage better than counting API names, yet it remains static model inference. For example, tools may misunderstand library wrappers, unreachable branches, or custom parameterization helpers. Every alert still requires inspecting code and real conditions, not just reading the `ERROR` level.

### 6.2. Fixing the Root Cause in the SQL Example

In `getUser` from Section 4, if the PostgreSQL driver supports `$1` placeholders, a basic fix is:

```js
async function getUser(req, db) {
  const rawId = req.query.id;
  if (typeof rawId !== 'string' || !/^[1-9]\d*$/.test(rawId)) {
    throw new Error('Invalid ID');
  }

  return db.query(
    'SELECT id, email FROM users WHERE id = $1',
    [rawId]
  );
}
```

Parameterization separates data from SQL syntax. In a real HTTP handler, map errors to responses per API contract, avoid exposing stack traces, and verify whether the caller **is authorized to read that email information**. Passing an injection rule does not solve authorization flaws.

## 7. CodeQL: Distinguishing Quality Queries from Security Queries

**CodeQL** builds a database representing code (depending on language/build mode), then executes queries. One query might locate **bug patterns or quality issues**, while another tracks data from an HTTP source to a sensitive sink. Picking the right **query suite/query pack** and scope is a vital setup task; never assume default configurations automatically run all security and quality queries simultaneously.

| Factor when configuring CodeQL | Quality goal | Security goal |
|---|---|---|
| Queries to choose | Bug patterns, error-prone constructs, appropriate reliability checks | Injection, unsafe deserialization, data exposure, misuse of sensitive APIs, etc. within supported scope |
| Analyzed data | Source, types, control flow, and necessary relations | Source–sink, propagation, guards, framework models, and relevant constraints |
| Priority outputs | Logic bugs or maintainability affecting developers | Exploitability, affected assets, and paths needing verification |
| Reporting | Location, rule description, query severity | Location, description, sometimes *paths* or data propagation steps |
| Missing-model handling | Add queries/tests tailored to codebase | Assess false-negative risk from missing framework/library models and supplement with dynamic tests |

Conceptual configuration flow:

```text
Check out exact commit
  → Select language and build/extraction mode
  → Create CodeQL database
  → Select query suite / query pack by goal
  → Run analysis and export SARIF or matching report
  → Tie findings to commit, rule, scope
  → Triage quality and security separately
```

In GitHub code scanning, configure a currently supported `github/codeql-action` version, result-writing permissions, languages, and build modes matching the repository. Query pack names, default capabilities, and declaration syntax can change; on real projects, consult documentation/versions for the deployed tooling. Never pick an assumed suite name and claim CI ran all necessary security queries.

### 7.1. A Multi-Step Finding Is Not Proof of Successful Exploitation

When CodeQL emits steps `HTTP input → service → repository → SQL`, it is a prompt to inspect data flow across functions. Verify **call context, whether the data source is genuinely untrusted, sanitization/parameterization mechanisms, and reachable execution paths**. If a query only returns the site of a dangerous API call, do not describe that output as complete *interprocedural taint* proof.

## 8. Classifying Severity, Confidence, and Risk

These are three distinct concepts often conflated when combining multiple tools:

| Concept | What does it describe? | Example |
|---|---|---|
| **Rule severity** | Level assigned by the rule/tool author to the issue class | `ERROR` in Semgrep, query/tool alert level |
| **Confidence** | Certainty that the alert reflects a true issue in the analyzed context | Rule sees a clear input → SQL path; or pattern has high mismatch rate |
| **Product risk** | Impact and likelihood of occurrence/exploitation against real assets | Financial data leak on a public API differs from undeployed demo code |

For example, `security-review-eval` carrying `ERROR` is **rule metadata**; if code only uses `eval` inside an internal dev tool lacking untrusted input, impact and policy differ. Conversely, a `WARNING` rule flagging token leaks from a production endpoint may warrant higher priority than high-volume code smells.

When aligning gates, establish an **internal taxonomy**, such as:

- **`QUALITY_STYLE`**: conventions and readability; auto-fixed or reviewed, rarely needing AppSec sign-off.
- **`QUALITY_CORRECTNESS`**: correctness or runtime reliability defects; may block build/test depending on impact.
- **`SECURITY_POTENTIAL`**: finding carrying a risk hypothesis without full proof yet; needs triage, verification, and an owner.
- **`SECURITY_CONFIRMED`**: verified security issue with concrete impact and conditions; prioritized for remediation by risk level.
- **`BLOCKED`**: tool or environment failed to run; never equivalent to "no issues."

These labels are **illustrative project conventions**, not default status lists provided by Semgrep, CodeQL, or GitHub. Other naming schemes work as long as they are clearly defined and traceable.

## 9. Designing Separate Quality Gates and Security Gates

A **gate** is a set of conditions a pipeline checks before advancing to the next stage. There is no technical reason forcing both gates to share identical thresholds.

| Scenario | Sample quality gate | Sample security gate |
|---|---|---|
| Pull request adds an unused variable | Require fix due to mandatory lint violation | No action unless security factor exists |
| Function complexity exceeds threshold | Surface tech debt or block per team policy | Open security request only if a specific risk path exists |
| Code concatenates HTTP input directly into SQL | May emit code smell depending on tool | Emit finding needing verification; block once confirmed risk meets blocking threshold |
| SAST scan fails to run due to misconfiguration | Log tool failure if it impacts quality checks | `BLOCKED`, never accepted as "0 security findings" |
| Security rule judged false positive | Do not count as quality bug | Close with rationale, evidence, narrow scope, and approver |
| High-severity confirmed security bug remains open | Other quality checks may PASS | Block release or require policy-approved exception |

### 9.1. Example Project Policy, Not a Universal Standard

Suppose a team operating a commerce API specifies:

```yaml
# INTERNAL POLICY PSEUDOCODE, not a directly runnable config file.
quality_gate:
  fail_on:
    - lint_required_rule_violation_on_changed_code
    - unit_tests_failed
  report_only:
    - technical_debt_in_existing_files

security_gate:
  fail_on:
    - new_confirmed_critical_or_high_finding
    - required_authz_test_failed
  require_review:
    - new_potential_security_finding
  blocked_is_pass: false
  exceptions_require:
    - approver
    - documented_reason
    - scope
    - expiry_date
```

This example expresses **a project team's policy decisions**, not a valid configuration for a specific product. In real CI, translate policies into an evaluation step over **normalized outputs**, checking exit codes, scan failure indicators, and exception states. Never conclude a job passed merely because a command produced a non-empty JSON file or `exit code 0`: exit code semantics and finding policies vary by tool/flags.

### 9.2. Baselines for Handling Legacy Findings

An older codebase may hold many pre-existing quality and security alerts. A **baseline** separates pre-existing findings from new findings introduced on the current commit/PR. Roll it out in phases:

1. Record baseline commit, rulesets, tool versions, and scanned scope.
2. Triage high-risk security issues in the baseline promptly; never treat "old bugs" as "accepted bugs."
3. Block **new findings** in designated categories to stop tech debt/risk growth.
4. Schedule remediation for **legacy findings**, prioritized by impact with dedicated deadlines.
5. When changing rules, query packs, or tools, recalibrate the baseline so alert increases from detection changes are not misread.

Baselines are a management mechanism, not **a guarantee of application security**. Never auto-suppress critical vulnerabilities simply because they existed before scanning began.

## 10. Illustrative CI/CD Workflow

You can split fast feedback on pull requests from deeper analysis on main/staging:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["Lint, format, type check"]
    B --> D["Quality gate"]
    D --> F{"Quality gate passes?"}
    F -- Yes --> C["SAST quality and security rules"]
    C --> E["Triage new security findings"]
    E --> G{"Security gate passes?"}
    F -- No --> H["Fix code and rerun"]
    G -- No --> H
    G -- Yes --> I["Build and unit tests"]
    I --> J["Deep analysis per policy"]
    J --> K["Deploy staging with synthetic data"]
    K --> L["DAST ZAP + API/authz tests"]
    L --> M["Reconcile risks before release"]
    M --> N["Release decision"]
    H --> A
```

The diagram shows **the two gates sequentially** to highlight transition conditions: once the quality gate passes, the security gate evaluates, and only when both pass does the flow continue. Real pipelines can run jobs in parallel, provided dependencies and aggregation ensure both gates are evaluated before building or releasing. During DAST testing, scan only authorized staging hosts, rate-limit traffic, and use synthetic data; never run arbitrary active scans on production. Authorization checks like customer A reading customer B's data require **two-account test cases**; ZAP Baseline alone cannot replace them.

### 10.1. Separating Config Files for Reviewer Readability

One way to organize in a repository (illustrative structure only, not mandatory) is:

```text
rules/
  quality.yml      # Standardization rules and anti-patterns for app code
  security.yml     # Rules carrying threat hypotheses and triage requirements
ci/
  quality-policy   # Policy mapping linter/test results to quality gate
  security-policy  # Policy evaluating security findings, exceptions, and risk
```

File layout alone does not enforce security isolation. You must **govern edit permissions on rules, review config changes, control rule bypasses, verify rules work properly**, and state applicability scopes explicitly. A PR attempting to edit `security-policy` to loosen gates must be reviewed by security owners per team process.

### 10.2. Preserving Pipeline Reproducibility and Security

- **Versions and scope:** save commit SHA, tool version, rule/config version, languages, scanned folders, and excluded folders.
- **Separate statuses:** `PASS`, `FAIL`, `BLOCKED`, `NEEDS_REVIEW`; failed jobs must never convert to `PASS`.
- **Sensitive data:** restrict access to SARIF/JSON/reports, mask credentials, tokens, and personal data in artifacts.
- **CI privileges:** jobs running untrusted PR code should not hold production secrets; credentials must be least-privilege and environment-scoped.
- **Time and performance:** run fast checks on PRs, heavier checks per branch/schedule as appropriate; never let unscanned code changes bypass directly to release.
- **Exceptions:** record approver, rationale, rule/location scope, expiration date, and review cadence; never disable entire rulesets to "turn reports green."

## 11. Reading, Verifying, and Handling False Positives

Triage steps may look similar during evidence gathering, yet **conclusion criteria** must differ by finding category:

1. **Identify type:** is the rule `quality`, `security`, or `both`? Does the alert describe a code smell, runtime defect, or vulnerability hypothesis?
2. **Read evidence:** file, line, rule/query ID, source/sink if available, relevant call paths, data, and applicable environment.
3. **Check feasibility:** is the call executed, is input untrusted, does data pass through a valid guard/sanitizer, and is the code actually deployed?
4. **Assess impact:** which data/assets are affected, what privileges does a caller need, what are exploitation conditions, and what compensating defenses exist?
5. **Reproduce safely:** use local tests or staging with synthetic data/accounts; never test against unauthorized systems.
6. **Decide:** fix, mark false positive with evidence, record insufficient evidence, or process a time-bound risk exception.
7. **Close the loop:** add regression tests, rescan, and store results on the fixed commit/version.

### 11.1. Example of a Quality Alert

Rule `quality-avoid-console-log` matches `console.log('Starting test fixture')` in a file used strictly to set up test environments. If policy only forbids `console.log` in production application code, this may be an **out-of-scope alert**, requiring updated scan conditions or precise exclusions. There is no need to file a security vulnerability ticket.

### 11.2. Example of a Security Alert

A rule flags `db.query(sql)` suggesting SQL Injection. If `sql` is built from a fixed constant or the driver already parameterizes properly through a verified wrapper, it may be a **rule false positive**. If HTTP input is concatenated into query syntax without a mechanism separating data from syntax, treat it as a real security issue. Conclusions rest on **source, propagation, sink, driver semantics, and reachable paths**, not just because a string contains the word `SQL`.

### 11.3. When Is DAST Needed for Verification?

For findings regarding headers/cookies, XSS, or endpoint behavior, **OWASP ZAP** or HTTP tests on staging help observe real responses. For resource ownership bugs, API tests need accounts A/B and each account's isolated data. Even so, **failure to reproduce in DAST does not prove SAST wrong**: the endpoint might be undiscovered, require login, or depend on unconfigured state. Some bugs only surface in production configs differing from staging; document remaining gaps explicitly.

## 12. Measuring Both Groups Without Creating Perverse Incentives

Metrics should reflect goals, with clear denominators and boundaries:

| Group | Useful metrics | What to avoid |
|---|---|---|
| Quality | PR lint/type-check pass rate, new bugs, test failure rate, prioritized tech debt | Equating higher lines of code with lower quality |
| Security | Time from detection to triage, time to fix verified bugs, open high risks, sensitive endpoint coverage | Measuring security solely by "0 SAST alerts" |
| Tool reliability | Scan job completion rate, analyzed files/languages, false positive rate among triaged findings | Counting timed-out jobs as clean results |
| Process effectiveness | Share of findings with owners, evidence, retest results, and valid exceptions | Generating duplicate tickets without action |

If a team has 20 security findings where 5 are confirmed and 15 lack sufficient info, do not report "20 proven vulnerabilities currently exist." Conversely, when a ruleset scans only selected folders, "no findings" does not prove the remaining folders are safe.

## 13. Practice Exercise: Classifying and Gating a Pull Request

Suppose an ordering service PR emits four findings:

| ID | Scan result | Additional info |
|---|---|---|
| `F-01` | Linter reports an unused import | Inside production code, no direct behavioral impact |
| `F-02` | Semgrep flags `console.log(...)` | Appears only inside a test helper |
| `F-03` | Security rule flags concatenating `req.query.id` into SQL | Orders endpoint deployed on staging |
| `F-04` | CodeQL highlights data path from HTTP input to sensitive function | Path passes through custom wrapper, sanitization unverified |

**Practice requirements:**

1. Tag each finding `quality/security/both` and state the rule's goal.
2. Identify which findings can be fixed directly vs which require source–sink or call-path triage.
3. Propose `PASS/FAIL/BLOCKED/NEEDS_REVIEW` status for **each gate** if `F-01` remains open, `F-02` is out of scope, `F-03` is confirmed injection, and `F-04` lacks sufficient evidence.
4. Design a staging API test using synthetic data to verify `F-03`; if the rule touches authorization, include accounts A/B.
5. Write a minimal exception description for a false-positive rule case: rule ID, location, rationale, evidence, approver, and review deadline.

**Solution guide:** `F-01` is quality, handled per the team's lint policy. `F-02` is also quality and may be out of policy scope if test helpers are exempt. `F-03` is security, requiring parameterized queries and retesting; once confirmed, it can block the security gate per policy. `F-04` is a security finding **needing review**; inspect the wrapper and data path before concluding, never closing it merely because "`F-03` already exists." The two gates can yield different outcomes; the release gate combines **mandatory controls and remaining open risks**.

## 14. Project SAST Setup Checklist

- [ ] Identified codebase, languages, frameworks, and folders/branches requiring inspection.
- [ ] Classified rules/queries by **quality, security, or both** goals.
- [ ] For security rules, documented sources, sinks, conditions, asset types, and analysis limits where possible.
- [ ] Separated reporting and handling policies for **quality gate** and **security gate**.
- [ ] Established triage guidelines for severity, confidence, risk, and handling false positives/false negatives.
- [ ] Created rule test suites with **must-detect** and **must-not-detect** samples.
- [ ] Defined baselines, new vs legacy findings, owners, remediation SLAs, and time-bound exceptions.
- [ ] Run Semgrep/CodeQL with version-controlled configurations and scan-scope logging.
- [ ] Verified failed jobs, timeouts, and unanalyzed files never count as `PASS`.
- [ ] Added staging API tests/DAST to verify risks dependent on runtime behavior.
- [ ] Restricted CI permissions, protected tokens, and scrubbed reports prior to sharing.
- [ ] Established root-cause remediation, regression tests, and post-fix rescan workflows.

## 15. Summary

**Code quality configuration** helps produce software that is readable, consistent, low-defect, and maintainable. **Security configuration** hunts for points that could lead to data compromise or trust-boundary bypasses, thus requiring source–sink, call-path, or application-behavior evidence to confirm risk. Both check types complement each other, yet **must not mechanically share a single metric or blocking threshold**.

In **DEVSECOPS_SAST_DAST**, configure Semgrep/CodeQL by objective and risk class, maintain versioned rules/queries and baselines, separate quality and security gates, handle false alerts transparently, and use **ZAP alongside API test cases** whenever observing a running application is needed. A good outcome is a pipeline that shows **what was checked, which findings require fixes, what evidence confirms the fix, and what remains unverified**—not simply a green badge or zero alerts.
