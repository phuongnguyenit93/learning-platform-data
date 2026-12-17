# Designing Quality Gates for New Code and Security Issues

## 1. A quality gate is not just a green button

In a Java Spring development team, every pull request (PR) typically mixes changes: business bug fixes, new APIs, access-control edits, and refactoring. Looking solely at alert totals across the entire repository makes a workable quality policy hard to enforce on legacy projects with thousands of pre-existing issues. Conversely, if a gate checks only coverage or duplication, a new change introducing a security vulnerability can still be merged.

**SonarQube** supports static source code analysis, issue classification, and **quality gate** evaluation over measurable conditions. The **Clean as You Code** approach focuses on keeping **new or modified code** at a defined quality bar while managing pre-existing debt on a separate track. When designing a security gate, the question is not just "did SonarQube report OK?" but:

- **How is new code defined?** PR relative to target branch, or long-lived branch relative to which baseline?
- **What rules are enabled?** Are there rules fitting the language, framework, and product risks?
- **Are security conditions measured on the target code?** Are there unaddressed new vulnerabilities, unreviewed security hotspots, or critical alerts?
- **Do coverage/duplication have valid data?** Did test reports and critical modules actually get analyzed?
- **Do results belong to the right commit/build?** Does the pipeline wait for server results and handle error states properly?
- **What did the tool not check?** SonarQube is one SAST/quality analysis layer; it does not replace Semgrep, CodeQL, ZAP, and authenticated authorization tests.

This lesson belongs to the **SAST with SonarQube** chapter of module **DEVSECOPS_SAST_DAST**, designed to help learners distinguish **SAST** from **DAST**, read/verify results, reduce false alarms, and integrate security checks into CI/CD. The lesson focuses on **designing quality gates for new code and security issues**: strict enough to prevent regressions, yet transparent enough not to block development over unsubstantiated conditions.

### 1.1. Learning objectives

After this lesson, you can:

1. Distinguish **Quality Profile**, **Quality Gate**, **analysis result**, **new code period**, and **issue workflow**.
2. Explain *Clean as You Code* and why new code takes priority without ignoring severe legacy risks.
3. Choose gate conditions for **security/reliability/maintainability**, **new-code coverage**, **duplication**, and **Security Hotspots Reviewed** when supported by version.
4. Distinguish **Vulnerability** from **Security Hotspot**, severity from review status, and SAST limitations.
5. Integrate SonarQube into PR/build CI on **the right commit, right branch, and right wait timing**.
6. Prevent scenarios where **scanner errors, missing modules, or missing coverage reports** are treated by the pipeline as PASS.
7. Design policies for handling **new findings, legacy debt, false positives, accepted risks**, and owner-backed exceptions.
8. Practice on a Java Spring lab, simulating changes with security flaws and testing the gate before wide rollout.

**Version note:** UI, metric names, Quality Gate conditions, rule classification experiences, and branch/PR analysis capabilities can differ across **SonarQube Server, SonarQube Cloud, versions, and feature tiers**. Thresholds, statuses, and examples in this lesson are marked as **illustrative policies**, not asserting every SonarQube version offers identical defaults. When deploying in practice, verify features and configs on the running instance.

## 2. Terminology: distinct concepts that cannot substitute for one another

| Term | Meaning | Common misunderstanding |
| --- | --- | --- |
| **Static analysis** | Analyzing code via rules without executing the app like DAST | Treating every issue as exploitable |
| **Quality Profile** | Set of analysis rules enabled for a language | Thinking it is the PASS/FAIL threshold |
| **Quality Gate** | Set of conditions on metrics or analysis states deciding quality | Thinking the gate detects vulnerabilities itself |
| **Project analysis** | One SonarQube analysis run on a project/branch/revision | Treating job completion as server evaluation completion |
| **New Code** | Code considered new per project/branch/PR baseline definition | Treating it as always every file in the commit |
| **Overall Code** | Full project code scope analyzed | Blaming legacy debt on a new PR |
| **Issue** | Finding emitted by a rule/model | Treating every issue as a confirmed vulnerability |
| **Vulnerability** | Result classified by SonarQube as a security issue needing fix/verification | Treating issue type as runtime proof |
| **Security Hotspot** | Sensitive code needing human contextual inspection | Treating every hotspot as a real vulnerability |
| **Security review** | Process verifying hotspots/findings against code/context | Clicking Reviewed without reading code |
| **Coverage** | Code portion confirmed executed by test reports per metric | Treating coverage as security test percentage |
| **Quality Gate Status** | Server evaluation outcome of gate conditions | Equating with scanner process exit code |
| **Security Gate** | Organization's overall security blocking policy | Assuming SonarQube covers all risk sources |

### 2.1. Quality Profile answers "what is detected?"

Suppose a Java team enables rules for:

- Concatenating untrusted data into SQL statements, if the SonarQube/engine version supports it.
- Insecure TLS configs, weak cryptographic algorithms, or dangerous input handling.
- Correctness/reliability bugs and code smells affecting maintainability.

**Quality Profile** determines active rule scope and may carry severity configs. If a rule for a flaw pattern is disabled or the language/framework is unsupported, the quality gate **cannot infer that flaw was eliminated** from a clean report.

### 2.2. Quality Gate answers "are acceptance criteria met?"

A **Quality Gate** may require:

~~~text
On NEW CODE per approved baseline:
  Security issues/new vulnerabilities: meet organization conditions
  Reliability/security ratings: meet approved thresholds
  Test coverage: meets threshold on measurable new code
  Duplicated lines: within threshold
  Security hotspots: reviewed when metric/policy supported
~~~

The gate does not replace **selecting rules, running the scanner, importing test reports, or verifying findings**. A system with high coverage and zero SonarQube issues yet missing user A/B authorization tests can still harbor BOLA.

### 2.3. Diagram from rules to PR merge decision

~~~mermaid
flowchart TD
    A["PR commit and source code"] --> B["Sonar scanner + Quality Profile"]
    B --> C["SonarQube server processes analysis"]
    C --> D["Issues, Hotspots, Measures on New Code"]
    D --> E["Quality Gate evaluation"]
    E --> F{"Gate met?"}
    F -->|Yes| G["Check complementary gates: SAST/DAST, tests, policy"]
    F -->|No| H["Investigate, fix code, or handle exception"]
    G --> I{"All release requirements met?"}
    I -->|Yes| J["Merge/release per workflow"]
    I -->|No| H
~~~

**SonarQube's gate is one key input**, not final release approval by itself. A passing gate does not confirm runtime authorization, MFA/SSO, API tenant isolation, or dependency vulnerabilities unless corresponding checks are included.

## 3. Clean as You Code: improving new code without distorting the risk picture

The **Clean as You Code** strategy encourages enforcing clear standards on **new or modified code** rather than forcing a long-lived project to fix all technical debt in one PR. Imagine:

~~~text
Legacy repository:
  260 pre-existing issues before measurement period
  Many files with low test coverage
  Some modules with high duplication

Pull request:
  Adds /lab/orders/search endpoint
  Edits SQL helper class and updates controller

Gate goals:
  Introduce no new critical security issues in new code
  New code meets coverage and duplication policies
  Preserve existing security controls

Separate goals, not forgotten:
  Plan remediation of the 260 legacy issues by risk
~~~

Never use "new code clean" to **hide a verified severe exploitable legacy flaw**. If a legacy vulnerability impacts sensitive data beyond risk appetite, the organization can set **additional overall-code/security release blockers** or dedicated remediation schedules. Keep **quality of new changes** distinct from **overall system residual risk**.

### 3.1. Two independent evaluation axes

| Axis | Question | Policy suggestion |
| --- | --- | --- |
| **New-code gate** | Does this PR worsen quality or introduce new flaws? | Strict on security, coverage, and duplication of new code |
| **Existing-risk management** | Which legacy backlog risks must be resolved before release? | Risk register, SLAs, owners, periodic assessments, and exceptions |

A project can pass the new-code gate yet **still be unfit for release** due to unmitigated legacy flaws. Conversely, heavy legacy debt does not have to block every small bugfix PR if policy tiers them appropriately.

### 3.2. "New code" does not mean "the entire modified file"

SonarQube determines **New Code** using comparison methods and SCM/branch data rather than blindly counting every line of changed files. A 2,000-line file with 15 edited lines does not automatically count as 2,000 lines of new code. However, large refactors, bulk formatting, file renames, and baseline mechanics can shift **new-code scope**; verify rather than assume.

### 3.3. What to check when defining new code

- Is the target a **short-lived PR**, a **release branch**, or a **long-lived dev branch**?
- Is the baseline defined by **reference branch, previous version, or time window**, per SonarQube capabilities?
- Is SCM blame/history complete enough for SonarQube to detect changes?
- Does the project or branch have an **approved, stable new-code definition**?
- When switching baselines, are **deltas in new lines, coverage, and issues** reported?

Changing the new-code definition can flip a gate from FAIL to PASS **without editing any source code**. That is a policy/measurement change requiring review.

## 4. Setting New Code Definition deliberately

Different SonarQube products and versions support different new-code period options. Commonly cited options include **previous version**, **reference branch**, and **number of days**, with availability varying by project/branch type. PRs typically compare against the **target branch** via PR analysis when supported.

### 4.1. Relative to reference branch

~~~text
Main branch: stable baseline track
Feature PR: delta relative to main
SonarQube PR analysis: new-code measures within changed scope
Quality gate: enforces conditions on PR
~~~

Sensible when measuring **feature new code** against general state. Yet a PR can be analyzed against the wrong baseline if the PR target is misconfigured, the server lacks PR analysis support, or checkout history is shallow. Verify **branch key, PR key/base, SCM, and commit SHA** recorded by the job.

### 4.2. Relative to previous release version

A project with explicit release cycles can compare against a **version baseline**. Declaring a new version shifts the new-code window as supported by the tool. Determine:

- Who is authorized to update project version/baseline?
- At which release step does the update happen?
- Would a version bump intended solely to "reset the gate" be detected?
- When a release branch lives for months, does new code still include changes needing inspection?

Never change versions arbitrarily to drop newly reported issues. Separate **product changes** from **metric-anchor changes**.

### 4.3. By number of days

A sliding time window suits some dev workflows, yet easily lets previously new code **age out of the measurement window** while bugs remain unfixed. If used, pair with **issue SLAs and overall risk controls**; never treat elapsed days as remediation.

### 4.4. Definition selection table

| Context | Option to consider | Risks to verify |
| --- | --- | --- |
| Pull request | Against target branch when PR analysis supported | Wrong base, missing SCM history, or PR metadata |
| Long-lived release branch | Reference branch or previous-version baseline per policy | Branch divergence and version shifts |
| Continuous deployment project | Reference branch or suitable new-code window | Baseline drift, overdue issues |
| Inherited legacy repo | Approved baseline + remediation register | Resetting baseline to "erase" issues |
| Multi-module monorepo | Per project/service inventory with owners | Unscanned modules or moved paths |

A good baseline has **an accountable owner, a known change history, and verifiability**. Never let developers lower standards inside the same blocked PR without policy-owner review.

## 5. Common quality gate metrics

SonarQube measures various quality and security attributes; display names, **classification models** (standard vs multi-dimensional by version), available conditions, and formulas vary. The table below describes **operational meaning**, not fixed defaults of one specific version.

| Group | What to evaluate | Do NOT infer |
| --- | --- | --- |
| **Security/Vulnerabilities** | New security findings or security rating per policy | Absence of all vulnerability classes |
| **Reliability/Bugs** | New correctness/reliability bugs | Absence of business-logic flaws |
| **Maintainability/Code Smells** | Maintainability/technical risk of new code | That a smell is a vulnerability |
| **Coverage on New Code** | New code recorded by test reports per metric | That security tests passed |
| **Duplicated Lines on New Code** | Ratio of duplicated lines within scope | That duplicated code is always insecure |
| **Security Hotspots Reviewed** | Hotspots requiring review marked per supported workflow | That reviewed hotspots were all fixed bugs |
| **New Issues** | Count/area of new issues under quality model | That all issue types/severities carry equal impact |

### 5.1. Security rating and vulnerability count

A gate may express conditions via a **passing security rating** or **new vulnerabilities/issues** limits depending on product/version/experience. Avoid configuring redundant conditions without knowing whether they interact differently. What matters is an **explicit commitment**:

> Reject new vulnerabilities violating policy in analyzed new code; when findings need verification, enforce triage workflows and approved exceptions.

An unverified high-severity finding may need **HOLD/NEEDS_TRIAGE** in the organization's composite gate, rather than assuming false positive or confirmed solely from its label.

### 5.2. Reliability and maintainability cannot substitute for security

Code with 0 bugs and 0 smells can still leak cross-tenant data. Code with a variable-naming smell does not imply SQL injection. Use **independent multi-dimensional gates**, set thresholds proportionate to risk, and never use an overall "quality score" to offset a **security blocker**.

### 5.3. Coverage is not security detection

If 95% of new lines are exercised by unit tests using an admin token, without a case where user B tries reading user A's resource, there is zero proof **object-level authorization** was tested. If coverage is 30% because JaCoCo reports were not imported, tests might still exist: distinguish **missing execution**, **missing report**, and **wrong report import**.

### 5.4. Duplication is a maintainability condition

Reducing duplication lowers the risk of copying bugs to multiple places, yet an SQLi finding must still be fixed even when duplication is below threshold. Likewise, a PR failing for **duplicated lines** must be reported as maintainability, not mislabeled as a vulnerability.

## 6. Sample quality gate for New Code and Security

The example below uses thresholds commonly referenced by teams to illustrate the reasoning, **not mandatory defaults for every SonarQube**:

| Illustrative condition | Illustrative threshold | Governance meaning |
| --- | --- | --- |
| New-code security | Zero unaccepted new vulnerabilities or failing security condition | Keep unhandled new security issues out of product |
| New-code reliability | Passing rating, e.g., grade A when supported | Avoid introducing correctness bugs per profile |
| New-code maintainability | Passing rating, e.g., grade A when supported | Preserve modifiability of new code |
| Coverage on new code | e.g., **≥80%** where eligible | Ensure test reports are imported and meaningful |
| Duplicated lines on new code | e.g., **≤3%** | Limit copy/paste in new code |
| New Security Hotspots Reviewed | e.g., **100% reviewed** when supported | Every new hotspot gets contextual review decision |

**80% and 3% are examples only**, not proof 80% fits every app or an assertion about presets in current versions. A controller handling payments, admin privileges, or sensitive data may need **full property-level security regression tests** even with high total coverage. With very few new lines, gates may apply **version-specific grace periods/special handling** for coverage; verify actual behavior before enforcing.

### 6.1. Gates should not "offset" failures

~~~text
New-code coverage: 95%         PASS
New-code duplication: 1.0%     PASS
New-code reliability: A        PASS
New-code security: FAIL        FAIL
Security hotspot review: DONE  PASS

Overall quality gate: FAIL
~~~

A failing security condition is never offset by very high coverage. This logic is vital when explaining why a PR with plenty of unit tests was still blocked.

### 6.2. Application gates outside SonarQube

Some policies cannot be expressed natively through built-in metrics, such as:

- Every new admin route must have **API authorization regression tests**.
- Zero **confirmed critical findings** in Semgrep/CodeQL beyond SonarQube's scope.
- ZAP DAST must achieve **authenticated coverage** on critical operations.
- Must **revoke test sessions and clean up fixtures** after staging tests.

Those requirements need **external composite gates** or complementary CI jobs. Never map an unrelated SonarQube metric and claim the risk is covered.

## 7. How does a Vulnerability differ from a Security Hotspot?

In SonarQube, a **Vulnerability** indicates a rule-assessed security flaw needing remediation or verification. A **Security Hotspot** points to code performing sensitive operations requiring **human contextual review** to judge safety. Their workflows, statuses, and gate criteria differ in part.

### 7.1. Distinguishing examples

| Code observation | May be reported as | Reviewer responsibility |
|---|---|---|
| User data concatenated into raw SQL sink | Vulnerability if engine/rule models it | Verify source, sink, parameterization, and path |
| Using sensitive cryptographic algorithms | Hotspot depending on rule | Verify purpose, mode, key handling, and threat model |
| Notable cookie or TLS config | Hotspot or vulnerability per rule | Inspect deployment/transport and policy |
| Request hits admin route missing auth check | May not be auto-detected | Use security review and A/B API authorization tests |
| Code looks like risky pattern yet has guard | Alert may still appear | Prove guard/protection and set right status |

Never equate **every hotspot with a confirmed vulnerability**. Marking a finding "reviewed" or "safe" post-review **does not prove other security controls are safe**.

### 7.2. Hotspot review workflow

~~~mermaid
flowchart TD
    A["New Security Hotspot"] --> B["Assign owner and read code/context"]
    B --> C{"Real risk per threat model?"}
    C -->|Yes| D["Open issue/fix; regression test"]
    C -->|No| E["Document safe rationale per workflow"]
    C -->|Unclear| F["Needs review / further investigation"]
    D --> G["Review outcome and evidence"]
    E --> G
    F --> B
~~~

Nodes and labels describe the **logical workflow**; exact UI status names vary by SonarQube version. What matters is **an accountable owner, evidence-backed decisions, and never closing hotspots merely to hit a review percentage**.

### 7.3. "100% reviewed" can be useful, yet insufficient

If a gate requires a percentage of hotspots reviewed, REVIEWED status alone does not prove:

- Issues were fixed.
- Reviewers had proper permissions/competence.
- "Safe" decisions recorded evidence rather than bulk clicks.
- Legacy-code hotspots were thoroughly assessed.
- Security bugs that do not raise hotspots were detected.

Pair **review governance**, vulnerability gates, risk acceptance, and real security tests. A team can hit 100% reviewed while leaving an unaddressed **confirmed SQL injection**: the release gate must still FAIL per security policy.

## 8. Quality Profile is the control point for rule coverage

A Quality Gate cannot fail on a rule **that never ran**. Thus gate design must always evaluate **Quality Profile** and language/framework compatibility.

### 8.1. Default profile vs custom profile

SonarQube provides vendor-recommended profiles often used as starting points; many teams build **inherited or customized profiles** tailored to Java Spring, TypeScript, Python, and internal systems. Never disable security rules just to lower issue counts and turn gates green. When a rule produces frequent false positives:

1. Collect **at least one positive case and one negative case**.
2. Verify whether the rule fits the active **language/framework/version**.
3. Triage source and sink to check if code already has a real guard.
4. If unsuitable, record **owner, rationale, coverage impact, and review date**.
5. Keep compensating checks (Semgrep, CodeQL, security tests) as needed.

### 8.2. Example per-module profile matrix

| Component | Language | Critical rule groups | Limitations to record |
| --- | --- | --- | --- |
| Orders API | Java | SQL, input handling, TLS, crypto | Custom SQL wrappers may remain unmodeled |
| Web UI | TypeScript | DOM rendering, unsafe API usage | Browser runtime context differs from static |
| Auth library | Java | Token handling, randomness, crypto | Business roles/ABAC still need tests |
| Data worker | Python | Deserialization, file/path, HTTP client | No inbound HTTP for ZAP spider |
| Config/infra | YAML/IaC | Only supported engines/rules | Never treat source SAST as replacing policy scanners |

### 8.3. Changing a profile is also a policy change

A team updating a profile from 600 to 400 active rules can drop finding counts **without fixing any code**. On changes:

- Record **before/after active rule IDs**.
- Test on the repository and **seeded vulnerable/fixed fixtures**.
- Compare **new/disappeared alerts**, confidence, and false-positive rates.
- Obtain AppSec and framework-owner review.
- Distinguish **rule-scope changes** from **code remediation** in dashboards.

If a rule's severity changes, re-evaluate **quality gate thresholds** too since issue counts or classifications may shift. Never change profiles and gates in the same PR with self-approval.

## 9. Test coverage and SonarQube: who produces data, who evaluates?

**SonarQube generally consumes test coverage reports generated by external test/coverage tools**, rather than executing all unit tests itself to infer covered lines. For Java, a common choice is **JaCoCo** emitting XML imported by the scanner. For JavaScript/TypeScript or other languages, report formats/properties differ.

### 9.1. Coverage data chain in Java

~~~mermaid
flowchart LR
    A["Java source + unit tests"] --> B["Maven/Gradle test"]
    B --> C["JaCoCo coverage XML"]
    A --> D["Sonar scanner"]
    C --> D
    D --> E["SonarQube measures new-code coverage"]
    E --> F["Quality gate condition"]
~~~

Scanner success does not prove **the test step ran**. Without a report, the scanner may show missing coverage or unexpected metrics. Gate evaluation must simultaneously verify **test job exit codes, JaCoCo XML existence/parsability, and source mapping**.

### 9.2. Illustrative Java reference configuration

~~~properties
# Illustrative properties; use in appropriate project/scanner config.
sonar.projectKey=orders-api-lab
sonar.sources=src/main/java
sonar.tests=src/test/java
sonar.java.binaries=target/classes
sonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml
~~~

Paths assume a **Maven Java** layout with standard build outputs. Actual paths vary with **multi-module, Gradle, aggregate reports, or build containers**. Verify against your SonarQube/scanner version rather than copying verbatim across repositories. An empty, stale, or commit-mismatched XML file **cannot serve as coverage proof**.

### 9.3. Checking new coverage with denominators

~~~text
Eligible lines in New Code:     120
Covered new lines:              96
Uncovered new lines:            24

Illustrative line coverage:      96/120 = 80%

Important question:
  New /lab/admin/audit authorization branch tested?
  Not answered by 80% line coverage alone.
~~~

SonarQube may combine **line/condition coverage** per metric and report definitions rather than simply covered lines / total lines. This example clarifies denominators, not replacing version-specific metric formulas.

### 9.4. Why can coverage never decide security by itself?

Suppose 100% of controller lines were exercised using an admin token, with zero tests of a regular user accessing another tenant's object. **BOLA/IDOR** can still exist. Add:

- **Positive control:** user A reads object A.
- **Positive control:** user B reads object B.
- **Negative control:** user B cannot read object A when policy forbids.
- **Cross-tenant:** user C cannot retrieve tenant A data.
- **Role separation:** regular user cannot invoke admin-only operations.

Coverage in quality gates shows **which code ran per reports**, whereas **security test assertions** verify authorization properties. The two complement rather than replace each other.

## 10. Duplicate code and new-code maintainability in gates

Duplication can copy authentication or input-handling logic across multiple places. Fixing a guard in one spot while missing copies raises risk. Still, duplication percentage **is not a direct metric of exploitability**.

### 10.1. Trade-off example

~~~text
PR A:
  New code coverage: 92%
  Duplicated lines: 9%
  New vulnerabilities: none detected
  Decision: FAIL duplication if policy <= 3%.

PR B:
  New code coverage: 95%
  Duplicated lines: 1%
  New vulnerability: potential SQL injection
  Decision: FAIL security despite good duplication.
~~~

For PR A, refactor duplicated code or process a policy exception; for PR B, verify/fix the SQL issue. Never assign security severity to duplication without evidence.

### 10.2. Areas requiring caution

- Generated code, migrations, and test fixtures may carry valid duplication; exclusions need review.
- Refactoring logic into a shared helper can make **dataflow paths harder to trace**; keep security regression tests intact.
- Reformatting many lines can shift **new-code denominators** and metrics; never game baselines to dodge gates.
- Low duplication does not guarantee a **DRY implementation** preserves authorization at every caller.

## 11. Integrating SonarQube scanner into CI/CD in the right sequence

The scanner analyzes source and pushes an **analysis report** to SonarQube server; in many workflows, the server performs **asynchronous analysis processing** before updating quality gate results. Therefore **scanner process exit 0** does not automatically mean **quality gate PASS**.

### 11.1. Standard pipeline

~~~mermaid
sequenceDiagram
    autonumber
    participant CI as CI Runner
    participant BUILD as Build + Tests
    participant SCAN as Sonar Scanner
    participant SERVER as SonarQube Server
    participant GATE as Trusted Gate Evaluator
    CI->>BUILD: Checkout exact commit, compile and test
    BUILD-->>CI: Build status + coverage XML
    CI->>SCAN: Run analysis with correct project/branch settings
    SCAN->>SERVER: Submit analysis report
    SERVER-->>SCAN: Submission/processing reference
    SERVER->>SERVER: Process analysis and evaluate gate
    SCAN-->>CI: Scanner completion/quality gate wait result
    CI->>GATE: Analysis ID + gate status + health evidence
    GATE-->>CI: PASS / FAIL / UNKNOWN
~~~

### 11.2. Lab scanner command example

~~~bash
# Run after compile/test and coverage report generation.
# SONAR_HOST_URL and SONAR_TOKEN must come from CI secrets/env.
sonar-scanner \
  -Dsonar.projectKey=orders-api-lab \
  -Dsonar.sources=src/main/java \
  -Dsonar.tests=src/test/java \
  -Dsonar.java.binaries=target/classes \
  -Dsonar.coverage.jacoco.xmlReportPaths=target/site/jacoco/jacoco.xml \
  -Dsonar.qualitygate.wait=true
~~~

In practice, use **SonarScanner for Maven/Gradle/dotnet** or the CLI fitting the project. This snippet **cannot run standalone** without server, token, source, build, and secret config; verify flags and URL/token mechanisms against your **running scanner version**. Never record tokens in command history, logs, or repos. Some integrations inspect gates via **status APIs/webhooks** rather than waiting inside the scanner process.

### 11.3. Three checks required before granting PASS

~~~text
1. Scanner health:
   Job ended validly, report submitted for right project/commit.

2. Server processing:
   Server finished processing matching analysis, quality gate status exists.

3. CI policy:
   Gate status passes and required external security jobs also pass.
~~~

If the scanner uploaded the report while the server is still processing, the right status is **PENDING/UNKNOWN**, never PASS. If the server returns ERROR on the quality gate, **block per policy**, never just log a warning and proceed.

### 11.4. Do not invent branch/PR metadata

In PR integrations, **projectKey, PR key, source branch, and target branch** are usually supplied by CI/plugins, varying by edition/plan. If configured manually, use parameters supported by **your running SonarQube version**. A PR scanned into main corrupts baselines or produces wrong verdicts. Never assume the scanner auto-detects every PR outside official integrations.

## 12. Handling asynchronous gate results without confusing build success

### 12.1. Differences among three status codes

| Step | Success means | Does NOT mean |
|---|---|---|
| Build/test exit 0 | Compile and test commands finished | Quality gate PASS |
| Scanner exit 0 | Scanner executed per contract | Server quality gate necessarily finished |
| SonarQube quality gate OK | Configured gate conditions met for that analysis | Entire runtime and supply-chain security verified |

When using scanner-supported **quality gate wait**, CI can receive FAIL via exit status or gate step. Either way, verify logs for **analysis ID/commit, server task status, gate result**, and metric presence.

### 12.2. A fail-open scenario to avoid

~~~text
Build: SUCCESS
Scanner: SUCCESS (report submitted)
SonarQube background task: PENDING
CI default: allowed to merge
Next morning server result: ERROR (new security issue)
~~~

The mistake is **allowing merge before the server evaluates the gate**. Use waiting or reliable webhooks/status checks bound to the **exact commit/revision**, treating timeouts as **UNKNOWN/BLOCKED**, never PASS.

### 12.3. External gate-check logic example

~~~text
if scannerFailed or reportInvalid:
    decision = SCAN_FAILURE
else if serverAnalysisTaskNotCompleted:
    decision = WAIT_OR_UNKNOWN
else if resultNotForRequestedCommit:
    decision = PROVENANCE_MISMATCH
else if gateStatusIsError:
    decision = QUALITY_GATE_FAIL
else if gateStatusIsOk:
    decision = CHECK_OTHER_REQUIRED_SECURITY_GATES
else:
    decision = UNKNOWN_OR_UNSUPPORTED_STATUS
~~~

This is **pseudocode**, not an executable API script. For a specific version, check exact API statuses, webhook signature verification, and CI result mapping. Never hard-code unknown statuses to OK.

## 13. Java Spring practice: SQL flaw in new code

A clear demonstration for security gates is **adding a search endpoint** and intentionally feeding input into raw SQL. Use flawed code only in **training repositories, synthetic databases, and authorized environments**; never deploy to production or public services.

### 13.1. Illustrative vulnerable version

~~~java
// VULNERABLE TRAINING EXAMPLE: never use in production.
@GetMapping("/lab/documents")
List<DocumentRow> findDocs(@RequestParam String category) {
    String sql = "SELECT id, title FROM lab_documents WHERE category = '"
            + category + "'";
    return jdbcTemplate.query(sql, documentRowMapper);
}
~~~

Here **category** comes from an HTTP query parameter and concatenates into **SQL syntax**. A rule tracking source→SQL sink may flag it; however **whether a specific SonarQube setup reports it** depends on analyzer, Quality Profile, taint capability, license/features, language, and version. Never guarantee any arbitrary ruleset catches every variation.

### 13.2. Fixed version using parameter binding

~~~java
@GetMapping("/lab/documents")
List<DocumentRow> findDocs(@RequestParam String category) {
    String sql = "SELECT id, title FROM lab_documents WHERE category = ?";
    return jdbcTemplate.query(sql, documentRowMapper, category);
}
~~~

This **illustrates binding an SQL value**; running in a real project needs corresponding imports, classes/interfaces, wiring, exception handling, and dependencies. **Dynamic table/column names or ORDER BY directions** cannot use value placeholders across all drivers; those cases need **structural identifier allowlists/mappings**.

### 13.3. Testing the gate with vulnerable/fixed pairs

| Test | Expected outcome |
| --- | --- |
| PR adds new raw SQL | Appropriate SAST rule flags finding if engine/rule capable |
| PR switches raw SQL to parameter binding | Matching finding disappears on the fixed path |
| Unit test with valid category | Endpoint continues working properly |
| Integration test with synthetic DB | No destructive payload needed; verifies input stays data value |
| Sonar scanner on exact commit | Coverage, rule IDs, and gate status are traceable |
| Query/Quality Profile lacks rule | Record detection gap, never call safe |

**Do not measure only whether SonarQube emitted an issue.** Build a **ground-truth fixture** with reviewers and verify **true positives, false positives, data paths, and quality profile impact**. If SonarQube misses due to analysis limits, supplement with appropriate Semgrep/CodeQL rules and security integration tests.

### 13.4. Never use test coverage to "hide" SQLi

Suppose a PR hits 97% coverage on new code while still concatenating `category` into SQL. High coverage only shows tests executed many lines; it does not prove tests verified **input cannot enter SQL syntax**. If SAST flags a policy-violating security issue, the gate must block despite good coverage.

## 14. Security Hotspot review model in pull requests

A **Security Hotspot** requires a competent reviewer to assess sensitive API/config usage in context. For instance, cookie creation, cipher selection, or sensitive data handling may raise hotspots per ruleset. For each hotspot:

1. Record **rule ID, file/line, commit, and relevant code**.
2. Understand **code intent**: login cookie, internal-only token, test fixture, or production?
3. Read **documentation and organizational requirements**, not just alert messages.
4. Check **threat model**: which data/credentials cross trust boundaries?
5. Gather **config/runtime evidence** if needed: TLS termination, cookie flags, deployment environment.
6. Set decision **safe/fix/further investigation** per running version workflow.
7. Save **reviewer, reasoning, evidence, and reopen conditions**.
8. If fixing, verify the patch in **new analysis and regression tests**.

### 14.1. Example hotspot record

~~~yaml
# Illustrative internal record, not a SonarQube API schema.
hotspot_review:
  project: orders-api-lab
  analysis_commit: abc123-lab
  rule_id: recorded-from-sonarqube
  location: src/main/java/lab/SessionController.java
  area: session_cookie_configuration
  reviewer: appsec-lab
  assessment:
    tls_termination: validated-on-staging
    cookie_flags: inspected_against_policy
    sensitivity: synthetic-session-lab
  decision: needs_fix_or_safe_with_evidence
  evidence_reference: restricted-review-record
  review_due: set-by-policy
~~~

Never treat **needs_fix_or_safe_with_evidence** as a valid SonarQube status; this is an illustrative lesson record. In real systems, use **official statuses supported by your SonarQube version**, ensuring reviewers grasp the consequences of marking hotspots "safe".

### 14.2. Hotspot reviewed yet unfixed

A hotspot reviewed and found **needing a fix** still poses risk until fixed. The condition "reviewed rate = 100%" **must not be read as "all hotspots fixed"**. Beyond review metrics, verify:

- Whether the finding moved to a security issue/ticket.
- Whether accepted risks carry an **approver and expiry**.
- Whether **tests verify the fix**.
- Whether any **security blocker exceeds threshold** per release policy.

### 14.3. Bulk hotspot reviewing is an anti-pattern

If every new hotspot is marked "Safe" within seconds lacking evidence, high reviewed rates prove only UI clicking. Enforce **review permissions, audit trails, spot checks**, and mandatory evidence rules for sensitive hotspot categories.

## 15. Workflow for handling Vulnerabilities and False Positives

For issues SonarQube classifies as vulnerabilities, a substantive triage flow includes:

~~~mermaid
flowchart TD
    A["SonarQube security issue"] --> B["Reconcile rule and code/path"]
    B --> C{"Hypothesis fits context?"}
    C -->|True| D["Verify scope and impact; create fix/test"]
    C -->|False with evidence| E["Reviewed false-positive disposition"]
    C -->|Insufficient| F["Needs verification with owner"]
    D --> G["Re-analyze + regression"]
    E --> H["Record rule/file/evidence, reopen on code change"]
    F --> B
    G --> I{"Right build and risk resolved?"}
    I -->|Yes| J["Verified outcome"]
    I -->|No| D
~~~

### 15.1. Severity, confidence, and verification are three separate questions

| Dimension | Question | Example |
| --- | --- | --- |
| **Severity/Impact** | If true, how severely does it affect this asset? | Cross-tenant data exposure can be critical |
| **Confidence/Precision** | How strong is the rule's evidence? | Has source→sink trace yet lacks wrapper model |
| **Verification status** | What did the reviewer confirm? | Needs review / Confirmed / False positive |

A high-severity issue **is not automatically confirmed**, and a low-severity issue **is not harmless** when sensitive data is impacted. If an issue needs pre-merge review, use an **external triage hold** alongside SonarQube's supported conditions.

### 15.2. False positives must have concrete evidence

Suppose a rule flags SQL injection on a query-builder helper, yet the actual implementation **keeps SQL structure fixed and binds all values properly**. Before marking false positive:

- Trace source to sink and read the helper implementation.
- Verify binding rather than trusting a function name like **safeQuery**.
- Check whether other overloads/callers accept **dynamic identifiers**.
- Record **source location, rule ID, reasoning, and reviewer**.
- Suppress only that occurrence/rule when needed, with **reopen conditions**.

Never disable an entire SQLi rule family over one false positive. Doing so can erase detection of real bugs in the next PR.

### 15.3. Accepted risk is not False Positive

- **False positive:** the rule's hypothesis is proven wrong at this location.
- **Accepted risk:** a real issue or recognized risk exists, yet an authorized owner accepts it **under defined conditions and time limits**.
- **Fixed:** code/config was fixed and verified via analysis/tests on the matching version.
- **Not reproduced:** insufficient basis to confirm or dismiss; may stem from environment or different fixtures.

Keep distinct statuses in issue trackers and composite gates. Once a risk acceptance expires, it can no longer justify a release PASS.

## 16. Handling Legacy Debt without excusing new flaws

*Clean as You Code* must never become an excuse to drop all accountability for legacy code. A practical program separates:

| Issue group | Strategy | Example |
| --- | --- | --- |
| **New security issues** | Block/triage immediately per policy | PR adds raw SQL |
| **New maintainability issues** | Quality gate on new code | PR copy-pastes large controller logic |
| **Existing confirmed critical vulnerabilities** | Risk-based release blocker or urgent deadline | Authz flaw in active API |
| **Existing medium/low debt** | Backlog with owner/SLA and burndown plan | Duplication in legacy module |
| **Existing security hotspots** | Review by risk level in priority order | Crypto, session, or TLS settings |
| **Unknown/unsupported coverage** | Add complementary scanners/tests | Unmodeled custom framework wrapper |

### 16.1. Never "reset baseline" to cure flaws

A PR fails due to a new vulnerability. If the team shifts the **new-code baseline** to the current commit, the issue may stop counting as new code. **Code was not fixed.** That is a measurement change, not remediation.

A solid policy restricts **rights to edit new-code definitions, Quality Profiles, and Quality Gates**, requires independent reviewers, and logs config diffs for audit.

### 16.2. Old flaws impacted by new code

Suppose an old issue sits in helper **UnsafeSqlBuilder**; a new PR does not touch the helper yet adds a controller calling it. SonarQube may record the issue on the **old line**, not necessarily the changed lines. The team must still weigh **new exposure/reachability** per threat model; **change impact analysis** and security review beyond strict new-code issue counts may be required.

Never use new-code definitions as an excuse to skip checking **affected paths**. If a change expands the exposure of old code, that is a **new product-level risk** even when SAST lists a historical issue.

## 17. Preventing false-green quality gates from insufficient analysis

A quality gate only evaluates **measures SonarQube received and computed** per config. This leaves blind spots if the scanner skipped source files, test reports were not imported, branches were misidentified, or a mandatory security rule did not run. Those gaps require **scan-health/coverage checks** alongside normal gate conditions.

### 17.1. Table of misleading scenarios

| Observation | Likely cause | Accurate status |
| --- | --- | --- |
| SonarQube 0 new vulnerabilities | Quality Profile lacks rules for custom SQL helper | **DETECTION_COVERAGE_GAP**, does not prove safety |
| Coverage blank yet gate has no effective condition | Missing JaCoCo report or zero eligible new lines | **MEASURE_UNKNOWN**, investigate cause |
| Scanner analyzed only one module | Misconfigured `sonar.sources`/build scope | **PARTIAL_SOURCE_COVERAGE** |
| Scanner exit 0, server task pending | Asynchronous processing step | **PENDING**, do not permit merge |
| Gate OK on old commit | Result fetched from previous analysis | **PROVENANCE_MISMATCH** |
| Security Hotspots 100% reviewed | All clicked Safe without evidence | **REVIEW_QUALITY_GAP** |
| New code empty due to altered baseline | Wrong new-code definition | **INVALID_BASELINE** |
| Project report succeeded yet PR analysis unsupported | Edition/integration lacks capability | **UNSUPPORTED_WORKFLOW**, pick compensating approach |

**Never equate UNKNOWN with 0 or NOT_RUN with PASS.** If a required check lacks data, the composite gate must block or HOLD per policy unless **NOT_APPLICABLE is explicitly verified**.

### 17.2. Verify analyzed files/paths

In a monorepo, inventory should show:

~~~text
Expected:
  orders-api/src/main/java
  shared-auth/src/main/java
  admin-api/src/main/java

Actually included:
  orders-api/src/main/java
  shared-auth/src/main/java

Missing:
  admin-api/src/main/java

Conclusion:
  SonarQube analysis is PARTIAL.
  Do not grant full-project security gate PASS.
~~~

Compare an **independent source inventory** against scanner-recorded inclusions/exclusions; do not just watch analyzed line counts go up or down. Some directories may use languages unsupported by SonarQube; document those limits and add fitting tools instead of pretending full coverage.

### 17.3. Three distinct "no data" cases

| Case | Example | Handling |
| --- | --- | --- |
| **Valid N/A** | Docs-only PR with no measurable source code per policy | Record rationale and verify scope |
| **Missing report** | Test job skipped, JaCoCo XML never generated | SCAN/MEASURE_FAILURE |
| **Parser/mapping failure** | JaCoCo XML exists yet source paths mismatch | FIX_INTEGRATION, rerun |

Gates should neither fabricate **100% coverage** for every N/A nor demand 80% on PRs with zero new code in a deadlocking way. Organizations must define how **eligible new code** is checked and align with SonarQube's version mechanics.

### 17.4. Monitor changes in Quality Profile

A run may scan every file yet miss critical rules. **Profile coverage** should track active rule IDs per language or approved control group:

~~~text
Required security controls:
  Java SQL injection analysis
  Unsafe redirect detection
  Insecure TLS/crypto checks

Active rule/profile selection:
  SQL analysis: missing for internal SQL wrapper
  Redirect rule: enabled
  TLS rule: enabled

Decision:
  Missing required control requires compensating check or approval.
~~~

SonarQube's native quality gate cannot measure every capability gap itself. Enforce this as an **external policy**, with owner and evidence, akin to verifying CodeQL Query Packs.

## 18. Managing PR scope, branches, and merge checks

Gate quality depends on **evaluating the exact target change**. CI running on a feature branch yet reporting to the default branch corrupts dashboards or breaks new-code calculation.

### 18.1. Identifiers that must align

| Data | Source | Why it matters |
| --- | --- | --- |
| **Repository/project key** | Owner-managed project config | Avoid posting reports to another project |
| **Source commit SHA** | CI checkout | Bind findings to exact revision |
| **PR identifier** | CI PR event | Separate this review from other branches |
| **Source/target branch** | CI metadata | Determine new-code baseline |
| **Build/test artifact** | CI build job | Match Java binaries and coverage accurately |
| **SonarQube analysis identifier** | Scanner/server response | Bind gate result to exact analysis |
| **Quality Profile/Gate versions** | Governed SonarQube policy | Reproduce decisions |

### 18.2. Branch analysis is not always identical to PR analysis

- A **long-lived branch** may use branch/project-configured new-code baselines.
- A **PR analysis** is built to inspect changes relative to target branch when supported by product/edition.
- On versions/plans lacking PR decoration/branch analysis, **acknowledge limits** and choose another supported workflow.
- Never claim scanning a **snapshot on main** equals pre-merge PR analysis.

### 18.3. Merge protection and trusted CI

A secure model:

~~~text
Merge requirements:
  Build/tests succeeded
  SonarQube analysis completed for exact PR revision
  Quality gate passed
  Required external SAST/DAST/security tests passed
  No unapproved security exception
~~~

If a fork PR carries untrusted code, never supply secrets/admin SonarQube tokens or high-privilege registry credentials to jobs executing contributor-editable code. Use **least-privilege tokens, protected trusted checks, and split branch/release permissions** per CI platform.

### 18.4. Freshness of results

An older run can PASS at commit **A**, then the PR force-pushes commit **B** introducing a new flaw. Merge gates must demand **B's** result, never accepting A's green badge. This is especially vital with asynchronous server processing or delayed quality gate callbacks.

## 19. Designing policy as an auditable contract

Even though **Quality Gate conditions** live inside SonarQube, teams also need a document **explaining values, thresholds, approvers, and missing-data handling**. Items beyond SonarQube's native scope should be enforced by a dedicated **trusted evaluator**.

### 19.1. Illustrative policy example

~~~yaml
# Internal governance PSEUDOCODE. NOT an executable SonarQube API/schema.
policy:
  id: spring-api-new-code-gate
  revision: approved-lab-v3
  target:
    project: orders-api-lab
    branches: PR-and-release-according-to-supported-edition
    require_exact_commit: true
  quality_profile:
    java_profile: reviewed-security-profile
    require_approved_security_rule_inventory: true
  new_code:
    definition: reviewed-reference-or-pr-target
    require_valid_scm_baseline: true
  sonar_conditions:
    security: no_unaccepted_new_vulnerabilities
    reliability: meet_approved_rating
    maintainability: meet_approved_rating
    new_code_coverage_percent_minimum: 80
    new_code_duplication_percent_maximum: 3
    security_hotspot_review: all_new_hotspots_reviewed_when_supported
  scan_health:
    required_modules: [orders-api, shared-auth, admin-api]
    require_test_report_if_eligible: true
    require_completed_server_analysis: true
    require_valid_sonar_gate_response: true
    reject_unknown_or_stale_analysis: true
  additional_security:
    require_role_object_regression_tests: true
    require_approved_other_sast_checks: true
    require_targeted_staging_dast_when_in_scope: true
  exceptions:
    owner_approval_required: true
    expiration_required: true
    audit_log_required: true
~~~

This is **not a file to import directly into SonarQube**. It aligns team policy before implementing via SonarQube UI/APIs and CI steps. The 80%/3% numbers and condition names are illustrative; map them onto **real metrics available in your version**.

### 19.2. Separating runnable gates from external policy

| Responsibility | SonarQube Quality Gate | External CI/trusted evaluator |
| --- | --- | --- |
| Security/reliability/new-code measures | Uses supported metrics/conditions | Verifies right analysis and policy |
| Coverage/duplication | Uses supported measures | Checks test reports, modules, denominators |
| Hotspot review metric | When version supports condition | Audits reviews, owners/evidence |
| Other CodeQL/Semgrep findings | Not in native Sonar metrics automatically | Separate composite gate |
| ZAP authenticated API coverage | Not an equivalent default metric | Checks DAST harness and scope |
| Time-boxed risk acceptance | Issue workflow can track status | Checks owners, expiries, and release controls |
| Security scan health | Scanner/server diagnostics | Fails safe on missing/stale reports |

If only **SonarQube quality gate OK** exists, release reports should state "SonarQube conditions passed for this analysis", never "all security tests passed" while external requirements remain unrun.

## 20. Exceptions, waivers, and gate governance rights

Not every issue can be fixed in the same PR; some are **evidenced false positives**, others carry approved risk acceptances. Exceptions must be tightly governed so gates never become rubber stamps.

### 20.1. Decision matrix

| Situation | Handling type | Appropriate outcome |
| --- | --- | --- |
| Confirmed SQLi in new code | Fix pre-merge or handle risk via authority | FAIL/HOLD per policy |
| Issue verified inapplicable | FP disposition with evidence | Avoid falsely blocking occurrence |
| Hotspot needing review | Assign reviewer | REVIEW_PENDING, never auto-Safe |
| Reviewed hotspot needs fix | Create remediation item | Never treat reviewed as fixed |
| Minor bug/maintainability with deadline | Time-boxed exception if policy allows | Record owner, scope, and expiry |
| Scanner skipped or missing module | Not an FP or finding waiver | SCAN_FAILURE/PARTIAL_COVERAGE |
| Unhandled legacy critical vulnerability | Risk escalation | Release blocker or appropriate-level approval |

### 20.2. Exception record template

~~~yaml
# Illustrative internal record; not a SonarQube issue API request.
exception:
  id: LAB-SONAR-024
  project: orders-api-lab
  issue_or_rule_id: recorded-reference
  analysis_commit: abc123-lab
  kind: risk_acceptance
  reason: documented-and-validated
  owner: application-security-owner
  approver: authorized-risk-owner
  scope: explicit-file-or-endpoint-and-release
  compensating_controls:
    - reviewed-staging-control
    - targeted-regression-test
  expires: managed-by-policy
  review_on_change: source-or-exposure-change
~~~

**Exceptions do not prove issues were fixed.** Retain original findings, acceptance rationale, affected assets, and expiry dates; when flows/endpoints change, re-review. Never let PR authors write exceptions with policy-editing rights to self-merge.

### 20.3. Changes requiring an independent reviewer

- Modifying **Quality Gate conditions** or thresholds.
- Modifying **Quality Profiles/rule activations/severities**.
- Modifying **New Code Definitions** or branch baselines.
- Adding **source exclusions** and **coverage exclusions**.
- Disabling coverage/hotspot checks because they FAIL frequently.
- Allowing **skip scanner** or handling errors via `continue-on-error`.

Each change should record **before/after, rationale, affected projects, approver, test evidence, and effective date**. Governance permissions act as a primary safeguard of the pipeline itself.

## 21. Exclusion types and coverage masking

Certain files may belong outside analysis or coverage: generated sources, test fixtures, vendor code, or non-logic migrations. Yet **source exclusion** and **coverage exclusion** have different consequences.

### 21.1. Excluding from source analysis

If a file leaves the scanner's **source analysis** scope, related rules and issues **may not be evaluated or observed**. Never exclude an entire **admin-api** directory just to silence one false positive. That is a **security detection coverage change** requiring review.

### 21.2. Excluding from coverage measurement

A file still gets analyzed for issues yet **contributes nothing to the coverage denominator** per config. Reasonable for generated code, yet easily abused to jump coverage from 55% to 95% without adding tests. Require:

- Specific, narrow file/path lists.
- Approved rationale and owner.
- Before/after comparison of **denominators**.
- Confirmation files hold no **security-sensitive business logic**.
- Re-review when generators or packaging change.

### 21.3. Test sources vs production code

Never configure paths so **src/test** counts as production source (inflating lines/skewing issues), or production code becomes test source to dodge gates. In Java, **sonar.sources, sonar.tests, and sonar.java.binaries** must match build structure; in monorepos, Maven/Gradle scanners may configure differently.

### 21.4. Policy baseline and minimum checks

~~~text
Change request:
  Exclude generated DTO source from coverage.

Checks:
  Confirm generated from schema and no business logic.
  Confirm still analyzed for relevant issues if required.
  Diff eligible line count and coverage threshold.
  Record owner/approval and rationale.
  Do not modify unrelated modules.
~~~

If an exclusion **drops required vulnerability detection**, require **compensating rules/tests** or authorized risk handling.

## 22. Combining SonarQube with Semgrep, CodeQL, and ZAP

SonarQube excels at maintaining **new-code quality, security rules, hotspot reviews, and PR feedback**, yet other security layers often need complementary tools.

| Issue class | SonarQube | Semgrep | CodeQL | ZAP/API tests |
| --- | --- | --- | --- | --- |
| Source anti-pattern | Detectable per profile/engine | Pattern/taint rules per config | Queries/semantic paths per pack | Does not read source |
| Source→sink SQL injection | Depends on analyzer/rule/model | Depends on rule/engine | Analyzes dataflow | Runtime evidence when reachable |
| SSL/TLS client config | Source rules per support | Source rules | Corresponding queries | Runtime TLS verification needs proper tool |
| Security Hotspot | SonarQube's review workflow | Different default taxonomy | Different default taxonomy | Not a code-review workflow |
| BOLA/IDOR | Aids code review, lacks full business policy | Can check guard patterns | Supports query models | Needs actor-object positive/negative tests |
| Cookie/CSP/security headers | Some config/source rules | Config/source rules | Some queries | DAST observes runtime headers |
| New code maintainability/coverage | Core gate strength | Does not replace test coverage | Does not replace test coverage | Does not measure code coverage directly |

### 22.1. Correlate findings without losing evidence

~~~text
Canonical issue: SEC-ORDERS-17

SonarQube:
  Issue near raw SQL builder on new code.
Semgrep:
  Pattern match in the same repository.
CodeQL:
  Taint path from controller to SQL sink.
ZAP:
  Lab observation on approved search endpoint.

Reviewer:
  One root cause, multiple evidence sources.
  Keep source paths, affected assets and test conditions.
~~~

Neither automatically call four alerts four separate vulnerabilities nor merge everything when **two distinct source paths or two services** are affected. Record **commit/image, role, endpoint, query/rule ID, and verification** before defining canonical issues.

### 22.2. Do not mistake tool consensus for truth

Two SAST engines can share similar rule patterns and both emit false positives. A ZAP result may be an environment HTTP 500, not injection proof. Rely on **ground truth, independent reviewers, and controlled lab tests** to decide.

### 22.3. DAST gates have their own conditions

For staging applications:

- DAST targets must be **authorized and match exact image/commit**.
- Test identities must **genuinely log in and verify via business responses**, not just hold configured tokens.
- Critical operations/roles/tenants must have **coverage and positive/negative assertions**.
- Active scans must bound **side effects, request budgets, and cleanup**.

A passing SonarQube gate cannot compensate for ZAP **AUTH_SETUP_FAIL** or missing authorization tests on new APIs.

## 23. Differences across versions, editions, and deployment modes

Gate design must start by identifying **where SonarQube runs, which version, and which feature tier is licensed**. Never use docs or videos from another version to assume the current UI has identical metrics or PR modes.

### 23.1. Facts to record

~~~text
Product: SonarQube Server or SonarQube Cloud
Product version / edition: recorded from authorized system
Scanner/integration: CLI, Maven, Gradle, .NET, GitHub/GitLab...
Supported analysis types: branch, PR, main (verified)
Quality model/experience: determined by version
Effective Quality Profile: per language
Effective Quality Gate: name and conditions
SCM/new code definition: value recorded in run
Permissions: project admin, quality profile admin, security reviewer
~~~

### 23.2. Why do versions/editions impact design?

| Capability | Points to verify |
| --- | --- |
| **Pull request analysis/decoration** | Do edition/plan and ALM integration support it? |
| **Branch analysis** | Which long-lived branch analysis and new-code definitions work? |
| **Rule/security analysis** | Which analyzers/rules/models exist for language/version? |
| **Quality Gate conditions** | Which metrics are selectable and split new/overall? |
| **Security Hotspot workflow** | What review statuses and change permissions exist? |
| **CI integration** | Does scanner/Action/plugin support quality gate wait or status APIs? |
| **Documentation/REST APIs** | Which endpoints and parameters apply to the running version? |

If a project runs a version/tier lacking PR analysis, never promise "SonarQube will comment on every PR" unverified. Configure **supported branch/main workflows** or **complementary tools**, clearly documenting the difference from PR-level gates.

### 23.3. Do not hard-code severity models

SonarQube versions differ in presenting **issue types, severities, software qualities, or ratings**. When comparing old vs new reports:

- Retain **raw rule ID, issue status, severity, and quality model**.
- Never guess mappings between old labels and new labels.
- Verify whether quality gate conditions still hold the same meaning.
- Test on **vulnerable and fixed fixtures** before rolling out.
- Report **dashboard deltas from model migration** separately from code regressions.

One core principle stays constant: **security issues require risk-based triage**, and metrics hold meaning only within **your running version's denominator and supported scope**.

## 24. Metrics to track after launching quality gates

A new gate may shine in week one yet introduce operational friction: false positives, timeouts, missing coverage reports, or environment-blocked PRs. Measure **effectiveness and cost**, not merely PR pass rates.

### 24.1. Metrics to track separately

| Group | Indicator | Meaning |
| --- | --- | --- |
| Gate effectiveness | New vulnerabilities/critical issues caught pre-merge | Measures regression prevention goal |
| False positives | Reviewed and dismissed issues | Signals rule/profile tuning or reviewer guidance needs |
| Time to triage | From new issue to reviewer disposition | Measures evidence clarity and review capacity |
| Fix turnaround | From confirmed issue to code change + verification | Measures remediation workflow |
| New-code coverage | Coverage and eligible denominator per PR | Never conflate with security test coverage |
| Duplication | Ratio of duplicated new code | Tracks maintainability |
| Hotspot review | Count/rate needing review, evidence quality | Never confuse with vulnerabilities fixed |
| Scan reliability | Scanner/network/background task failures | Measures pipeline health |
| Scope completeness | Expected vs actual modules/languages/rules | Catches green-but-incomplete scans |
| Exception aging | Overdue waivers, remaining risk acceptances | Prevents permanent exceptions |

### 24.2. Dashboards should not show a single PASS rate

~~~text
Monthly DevSecOps dashboard:
  PRs with valid SonarQube analysis: 98%
  Quality gate passed among valid analyses: 84%
  New security issues verified: 7
  Security Hotspots pending review: 3
  Legacy confirmed high-risk issues outstanding: 2
  Scanner/coverage failures: 5
  Missing or expired exceptions: 1
  DAST required role coverage: 90% in staging subset
~~~

Numbers above are **purely illustrative**. Key insight: **84% gate PASS** reveals nothing about 5 scan failures or legacy issues. Report **denominators and exclusions** too, avoiding KPIs that incentivize disabling rules to raise green percentages.

### 24.3. Analyzing impact of gate changes

Lowering coverage threshold from 80% to 50% raises gate PASS rates even with identical tests. A governance report must show:

~~~text
Policy revision: before/after
Reason: approved business/engineering rationale
Affected projects and number of PRs
Historical results under old vs new thresholds
Security regressions not covered by the new policy
Owner, approver, effective date, review date
~~~

Never aim for **"100% green PRs"** independent of vulnerability detection. The right goal is **trustworthy, timely, fixable feedback with measured blind spots**.

## 25. Case study: PR has high coverage yet contains a security flaw

### 25.1. Hypothetical context

Java Spring project **orders-api-lab** has:

- Main branch holding 200 code smells and several legacy security hotspots.
- Quality Gate configured on New Code with illustrative conditions **coverage ≥80%**, **duplication ≤3%**, and profile-based security/risk conditions.
- PR adding a search endpoint and changing an SQL helper.
- CI running unit tests, JaCoCo, and SonarQube analysis.

First analysis run:

~~~text
PR source commit: lab-commit-A
New code coverage: 96%
New code duplicated lines: 1.1%
New reliability issues: 0
New maintainability issues: 0 (per selected conditions)
New security issue: 1 suspected SQL injection
New Security Hotspots: 1 reviewed safely with evidence
Effective Quality Profile: includes a SQL rule relevant to the sample
SonarQube quality gate: FAIL due to security condition
~~~

All numbers are **scenario data**, not real SonarQube run outputs.

### 25.2. Why must the PR be blocked?

Quality Gate is not an average of factors. Under policy, one new SQL injection cannot be offset by 96% coverage. Team must:

1. Verify **issue location, rule ID, flow, and SQL helper implementation**.
2. Check whether input is truly user-controlled or constant data.
3. If confirmed, switch to **parameter binding** and add regression tests.
4. Never alter Quality Profile or new-code baseline to make the issue vanish.
5. Rerun analysis on **the exact new commit**, waiting for server gate results.
6. Run API tests on synthetic DB if behavior verification is needed.

### 25.3. Subsequent run after fix

~~~text
PR source commit: lab-commit-B
Vulnerable query construction: replaced by parameter binding
Unit/integration tests: PASS
Coverage report: imported and validated
Required modules: all analyzed
New security issue: no longer reported for that path
SonarQube analysis: complete for commit B
Quality gate: OK by configured conditions
External API authorization tests: PASS
Release decision: eligible for review/merge per policy
~~~

Mark the issue fixed only with **source fix + new analysis + regression** evidence. If it vanished only because a profile rule was disabled, that is **not valid remediation**.

### 25.4. Variant A — Fix exposes a flaw in legacy code

Suppose a PR edits routing logic and makes an **existing admin helper** reachable from a public route, while the helper code sits in a legacy file. Strict new-code issue counts may underreport the new risk. Perform **change-impact review**, role/tenant tests, and possibly CodeQL/Semgrep or API tests. Quality gate results never waive responsibility for checking **exposure changes**.

### 25.5. Variant B — Gate OK despite missing JaCoCo XML

If test reports fail to generate and a project lacks an effective coverage condition for PRs, SonarQube might not block as expected. **Never infer 100% coverage or passing tests.** Scan-health jobs must check **JaCoCo report existence/validity and module coverage**, holding if evidence is absent.

### 25.6. Variant C — Security Hotspot bulk-"reviewed"

A PR introduces one new hotspot; reviewer marks safe without reading context. Reviewed rate hits 100% without rationale. Enforce **review-quality checks** and reviewer ownership; never accept bulk actions as safety proof. If a hotspot needs fixing, track an issue and remediation workflow even if the reviewed metric passed.

## 26. Testing the Quality Gate itself: do not test only the application

A gate is release-orchestrating code/policy, so **the gate itself must be tested**. The goal is not breaking real SonarQube servers, but using **mock analysis responses, fixture projects, and CI labs** to prove missing or abnormal states never flip to PASS.

### 26.1. Self-test matrix

| ID | Hypothetical lab input | Expected |
| --- | --- | --- |
| QG-01 | Right commit, scan complete, all conditions met | PASS per policy |
| QG-02 | New vulnerability breaches security condition | QUALITY_GATE_FAIL |
| QG-03 | New-code coverage below threshold with eligible code | QUALITY_GATE_FAIL |
| QG-04 | New-code duplication above threshold | QUALITY_GATE_FAIL |
| QG-05 | Unreviewed hotspot when policy requires review | HOLD/FAIL per metric and version |
| QG-06 | Hotspot reviewed yet review record lacks evidence | REVIEW_QUALITY_FAIL in external evaluator |
| QG-07 | Scanner exited non-zero | SCAN_FAILURE |
| QG-08 | Scanner submitted report, server task PENDING | WAIT/UNKNOWN, never PASS |
| QG-09 | Server task FAILED/CANCELLED | ANALYSIS_FAILURE |
| QG-10 | SonarQube report from older commit | PROVENANCE_MISMATCH |
| QG-11 | Missing JaCoCo XML despite eligible new code | COVERAGE_REPORT_MISSING |
| QG-12 | Admin module excluded without approval | PARTIAL_SOURCE_COVERAGE |
| QG-13 | New code empty due to wrong SCM/PR baseline | INVALID_BASELINE |
| QG-14 | Quality Profile lacks mandatory security rule | PROFILE_COVERAGE_GAP |
| QG-15 | Report JSON/API parsing broken | INVALID_REPORT |
| QG-16 | Expired risk acceptance | EXCEPTION_EXPIRED |
| QG-17 | Docs-only README PR, policy allows evidenced N/A | Valid NOT_APPLICABLE for source-specific conditions |
| QG-18 | Open confirmed legacy critical issue | Release HOLD per risk policy even if new-code gate OK |
| QG-19 | New public route invokes unsafe legacy helper | Supplemental security review, not just new-line gate |
| QG-20 | SonarQube PASS yet authenticated DAST check FAIL | Overall security release gate FAIL/HOLD |

Labels like **PROFILE_COVERAGE_GAP** are **explanatory internal names**, not necessarily native SonarQube API statuses. Self-tests should map onto actual outputs of your trusted evaluator.

### 26.2. Three critical invariants

~~~text
Invariant A:
  A missing, stale or failed analysis cannot create PASS.

Invariant B:
  Passing coverage and duplication cannot offset
  a policy-blocking security issue.

Invariant C:
  Changing rules, baselines or exclusions without approval
  cannot create an authorized PASS.
~~~

### 26.3. Test behavior when pipelines are interrupted

A runner may time out, be canceled, or lose connectivity after submitting a report. In such cases:

- Jobs must never **reuse status from a previous run**.
- Record **analysis identifier, commit, server task ID, or equivalent** per integration.
- When receiving callbacks/webhooks, verify they belong to the exact run.
- On timeout, status must be **UNKNOWN/BLOCKED or retry** per policy.
- Never disrupt production SonarQube servers to test this; **mock/task fixtures** suffice.

### 26.4. Separate security alerts from tooling failures

A `QUALITY_GATE_FAIL` from SQLi differs from a `SCAN_FAILURE` when the server cannot analyze. Both may block merging, yet demand different owners and actions:

| Category | Primary handler | Action |
| --- | --- | --- |
| Security issue | Developer + AppSec | Triage, fix, regression test |
| Coverage issue | Developer + test owner | Add tests, fix JaCoCo report |
| Scanner/server issue | CI/platform owner | Restore scanner, credentials, server tasks |
| Baseline/profile governance | Project/AppSec admin | Review policy/version/config |
| Risk exception | Owner and risk approver | Approve, set expiry, verify compensating controls |

Never let **recurring infrastructure errors** become a permanent excuse to turn off security gates.

## 27. Hands-on exercise: designing a New Code Gate for Java Spring

### 27.1. Lab description

Learners receive a team-managed **Java Maven repository and lab SonarQube**; all data is synthetic with no production links. The repo holds three modules:

~~~text
training-orders/
  orders-api/
    src/main/java/lab/orders/
    src/test/java/lab/orders/
  shared-auth/
    src/main/java/lab/auth/
    src/test/java/lab/auth/
  admin-api/
    src/main/java/lab/admin/
    src/test/java/lab/admin/
~~~

Assume a clean baseline `main` branch, and a PR adds **GET /lab/orders/search**. Teams can use Maven, JaCoCo, and suitable scanner integrations; tools must be preconfigured by the lab owner.

**Running exploits or active scans against unauthorized servers is not part of the exercise.** The exercise uses intentionally vulnerable lab code and a synthetic database preventing real side effects.

### 27.2. Task A — Lock down Quality Profile and New Code Definition

Complete the table:

| Information | Learner deliverable |
| --- | --- |
| SonarQube product/version/edition | Value verified by lab owner |
| Project/branch/PR analysis support | Yes/no and fallback approach if unsupported |
| Java Quality Profile | Name, key security rule groups |
| Quality Gate | Name, new-code security/reliability/coverage/duplication conditions |
| New Code Definition | PR target/main/reference baseline or supported method |
| Owners/approvers | Developer, AppSec reviewer, CI/platform owner |
| External security checks | Semgrep/CodeQL, API auth tests, ZAP on authorized staging |

If the lab SonarQube lacks PR features per edition, learners must **document the limitation and use a workflow supported by that version**, never claiming PR checks ran when scanning only a default branch.

### 27.3. Task B — Build vulnerable and fixed code pairs

Use the Java Spring raw SQL and parameter binding snippets from section 13, ensuring the **lab project builds and passes tests**. Requirements:

1. **Vulnerable variant:** HTTP `category` flows into raw SQL concatenation.
2. **Fixed variant:** `category` is bound as a parameter value.
3. **Unit/integration tests:** endpoint returns valid fixture data without breaking functionality.
4. **Security regression:** verifies query construction without needing destructive payloads.
5. **Ground truth:** reviewer explains why the flaw is source→sink SQL syntax.
6. **SonarQube evidence:** rule ID/issue if present, project, commit, new-code scope, quality gate result.

If the Quality Profile/engine does not detect the vulnerable variant, record **DETECTION_COVERAGE_GAP** and test with capable tools (Semgrep/CodeQL) in the lab. Neither skip the exercise due to missing alerts nor fabricate findings.

### 27.4. Task C — Verify test coverage and gate

Scenarios:

~~~text
Case C1:
  PR adds tested business logic
  New-code coverage: 92%
  New-code duplication: 1.5%
  No blocking new security issue
  Expected: Sonar conditions PASS if all required metrics valid.

Case C2:
  Same PR with missing JaCoCo XML
  Expected: coverage evidence failure; external gate must not auto PASS.

Case C3:
  Same PR with raw SQL vulnerability candidate
  New-code coverage: 96%
  Expected: security finding reviewed; gate FAIL/HOLD if policy-blocking.

Case C4:
  PR excludes admin-api without approval
  Expected: PARTIAL_SOURCE_COVERAGE, independent of Sonar status.
~~~

Reconcile against **actual policy and metric support of your SonarQube version**. If a condition is absent in that version, never fill in PASS; note the need for a supplemental evaluator or approved design adjustment.

### 27.5. Task D — Triage Security Hotspot

Create or use a lab-owner-approved synthetic hotspot, such as cookie/session config code in the lab. For each item:

- Record **rule, location, context, reviewer**.
- Check threat model and related configs.
- Decide **safe, needs fix, or needs investigation** with evidence.
- Check review metrics per policy, if supported.
- Ensure **reviewed is never read as fixed**.

Never use production accounts or alter real app authentication policies solely to trigger a hotspot.

### 27.6. Task E — Integrate PR/build gate

Design the pipeline:

~~~yaml
# Illustrative DAG, not runnable GitHub Actions/GitLab CI YAML.
jobs:
  build_and_test:
    output: [compiled_sources, jacoco_xml, source_commit]
  sonar_analysis:
    needs: [build_and_test]
    input: [source_commit, approved_profile, new_code_baseline]
    output: [analysis_id, scanner_status]
  quality_gate_wait:
    needs: [sonar_analysis]
    checks: [server_task_complete, exact_commit, gate_status]
  security_controls:
    needs: [build_and_test]
    checks: [required_rule_inventory, coverage, authorization_tests]
  merge_decision:
    needs: [quality_gate_wait, security_controls]
    fail_on_unknown_or_incomplete: true
~~~

Learners must explain what happens when:

- Scanner fails or produces no analysis ID.
- Server task times out.
- Gate PASSES yet used an old commit.
- SonarQube gate is OK yet API authorization tests FAIL.
- Quality Profile was modified in the same PR.

### 27.7. Task F — Final report

Submit a report including:

1. **Scope and authority:** repo, server, runner, lab access permissions.
2. **Analysis provenance:** commit, branch/PR, server version, scanner version.
3. **Profile/gate:** active rules, new-code definition, conditions/thresholds.
4. **Report validity:** source/modules, JaCoCo XML, analysis/server task.
5. **Findings:** new vulnerabilities, hotspots, false positives, risk exceptions.
6. **Triage evidence:** source→sink/path, fix, and tests.
7. **External checks:** Semgrep/CodeQL/DAST/API when required.
8. **Decision:** PASS/FAIL/HOLD with individual reasons, not just a badge.
9. **Owners:** who fixes code, who handles scanner, who approves risk.
10. **Cleanup:** if stateful tests ran in sandbox.

### 27.8. Grading rubric

| Criterion | Passing bar |
| --- | --- |
| New-code definition | Clear, stable, and fits branch/PR |
| Security conditions | Policy-breaching security issues cannot be offset |
| Quality Profile | Rules/security coverage governed |
| Coverage/duplication | Valid data, explainable thresholds |
| Hotspot review | Distinguishes review/safe/fix with evidence |
| CI integration | Waits for exact server analysis, commit, and gate status |
| Scan health | Missing reports/modules/rules never turn into PASS |
| Legacy risk | Risk register/blockers scaled to severity |
| Tool boundaries | Never treats SonarQube as replacing DAST or API authorization |
| Safety | Uses vulnerable code and test identities only in authorized lab |
| Auditability | Policy version, owners, and reviewed changes tracked |

## 28. Self-assessment questions

**Question 1.** How do Quality Profile and Quality Gate differ?

**Question 2.** What problem does Clean as You Code solve when a project has heavy existing debt?

**Question 3.** Does a PR editing 10 lines in a 2,000-line file necessarily count as 2,000 lines of New Code?

**Question 4.** Why can changing the New Code Definition alter gate outcomes without editing code?

**Question 5.** When does a new-code gate PASS yet the product remains unsafe to release?

**Question 6.** Does Security Rating A or 0 new vulnerabilities prove zero BOLA/IDOR exists?

**Question 7.** Is a Security Hotspot equivalent to a verified Vulnerability?

**Question 8.** Why does Security Hotspots Reviewed = 100% not guarantee all security problems are fixed?

**Question 9.** A project has 95% new-code coverage yet SonarQube reports a raw SQL vulnerability candidate. What should the gate do?

**Question 10.** Does SonarQube generate coverage itself from code or usually consume test runner/coverage reports?

**Question 11.** In Java Maven, what role does JaCoCo XML play for SonarQube?

**Question 12.** If JaCoCo reports are missing, can coverage be set to 100% on small PRs?

**Question 13.** Why does 80% coverage not prove user/tenant authorization was tested?

**Question 14.** How does duplication relate to security, and why should it not replace a security gate?

**Question 15.** Does scanner process exit 0 guarantee SonarQube server finished computing the Quality Gate?

**Question 16.** When server analysis is PENDING or timed out, what is the right conclusion?

**Question 17.** Why bind quality gate results to the exact source commit and PR base?

**Question 18.** If a SonarQube version/edition lacks PR analysis, what should be done?

**Question 19.** What conclusions are affected when a Quality Profile disables a noisy SQLi rule?

**Question 20.** How do false positive, accepted risk, and fixed differ?

**Question 21.** Can a PR author self-approve an exception to bypass a new security issue?

**Question 22.** How do source exclusions differ from coverage exclusions?

**Question 23.** A PR passes the new-code gate yet just made sensitive legacy code reachable from a public route. How should it be handled?

**Question 24.** In multi-language/monorepo setups, why inspect module inventories?

**Question 25.** SonarQube shows Quality Gate OK yet ZAP failed to authenticate against privileged APIs. Can the release security gate PASS?

**Question 26.** Should a SonarQube issue and a CodeQL path on the same SQL helper automatically count as two root causes?

**Question 27.** Why test the gate itself with missing reports, scanner failures, and stale results?

**Question 28.** Can an expired risk acceptance still count as valid for release?

**Question 29.** When upgrading SonarQube/rule models lowers issue counts, can we conclude vulnerabilities were fixed?

**Question 30.** What minimum information must a trustworthy gate completion report include?

### Suggested answers

1. **Quality Profile** defines rules run per language; **Quality Gate** defines metric/analysis conditions returning OK/ERROR per policy.
2. Focuses on avoiding new debt and maintaining quality on changes while managing legacy risks separately by priority.
3. No. New Code is measured via SCM/baselines and product logic; inspect actual results rather than assuming the whole file.
4. Shifting baselines changes which code counts as New Code and alters denominators even with unchanged source.
5. When confirmed critical vulnerabilities remain in overall/legacy code, API authorization tests are missing, or DAST scans are invalid.
6. No. SAST rules/models only cover supported patterns; BOLA needs actor-object/tenant tests.
7. No. Hotspots are areas needing human context review; vulnerabilities are analyzer hypotheses of security flaws.
8. Reviewed only records review completion, not fixes or valid risk acceptance.
9. Never let coverage offset security conditions; triage and fix or handle authorized exceptions.
10. SonarQube typically imports reports from other tools; the scanner does not replace all test runners.
11. Holds JaCoCo coverage data so SonarQube computes Java metrics; must map to the exact source/build.
12. No. Missing reports represent a data gap; verify eligible code and policy rather than forcing PASS.
13. Line/branch coverage does not ensure tests checking user B reading A's data or negative role assertions.
14. Duplication measures maintainability and can spread bugs, yet does not directly measure vulnerability severity or exploitability.
15. No. Scanner may only have uploaded the report while the server processes; wait for/fetch exact analysis status.
16. PENDING/UNKNOWN/HOLD or retry per policy, never PASS from stale results.
17. Prevents applying commit A's gate to commit B or comparing PRs against wrong target branches.
18. Document the limitation and use an official workflow supported by that version; never claim PR gates ran when unsupported.
19. Drops corresponding detection capability; profile changes require review and supplemental tools/tests as needed.
20. FP proves hypothesis false; accepted risk is time-boxed acceptance of real risk; fixed means remediated and verified.
21. Not when policy requires independent reviewers/risk approvers; prevents self-bypassing gates.
22. Source exclusions stop rule analysis on files; coverage exclusions alter coverage denominators while files may still be analyzed for issues.
23. Run change-impact/security reviews and test exposed paths, not just checking New Code line issue counts.
24. To catch skipped admin/auth modules or unsupported languages masquerading as full scans.
25. No. DAST AUTH_SETUP_FAIL and missing protected operation coverage block composite security gates.
26. Not automatically. Inspect root cause/paths/commits while preserving both observations and affected assets.
27. To ensure missing/unknown never flips to PASS and evaluations target the exact commit and time.
28. No. Expired waivers must be re-reviewed/re-approved or resolved per policy.
29. No. Quality Profile/rule/measurement shifts may explain it; compare source and before/after findings.
30. Project, commit, branch/baseline, scanner/server versions, rules/profiles/gates, report health, coverage/modules, findings, hotspot decisions, risk exceptions, and owner-backed decision.

## 29. Common misconceptions to correct immediately

| Misconception | Accurate view |
| --- | --- |
| "Quality Profile is the Quality Gate." | Profile selects rules; Gate evaluates post-analysis metrics/conditions. |
| "Gate OK means SonarQube found all vulnerabilities." | Applies only to analyzed rules, languages, scopes, source, and timing. |
| "Enabling the most rules makes the best gate." | Balance relevance, precision, performance, and false-positive triage. |
| "Clean as You Code lets us ignore all legacy vulnerabilities." | Legacy risks still need SLAs, owners, and proper release blockers. |
| "New Code always equals the entire edited file." | New Code relies on baselines/SCM and product logic. |
| "Changing baselines so bugs aren't new means fixed." | That changes measurement, not the root cause. |
| "0 vulnerabilities means zero authz flaws." | Static analyzers cannot automatically know all role/tenant/business policies. |
| "Security Hotspot is definitely a vulnerability." | It marks locations needing context review; outcomes may be safe or need fixing. |
| "100% Reviewed means 100% hotspots fixed." | Reviewed reflects workflow completion, not remediation. |
| "95% test coverage guarantees strong security." | Security properties require explicit assertions, not just executed lines. |
| "If coverage report is missing, reuse old results." | Wrong-build/commit data is invalid; block or rerun. |
| "Sonar scanner exit code 0 means Quality Gate OK." | Server may still process analysis; confirm gate status. |
| "Previous commit's PASS gate applies to new PRs." | Results must bind to the exact revision/branch/analysis. |
| "Low duplication offsets high security issues." | Gate conditions must not offset security blockers. |
| "Coverage-excluded files aren't scanned." | Coverage exclusion and source analysis exclusion have distinct effects. |
| "Disabling noisy security rules improves security." | It may merely shrink detection capability. |
| "High-severity issues are definitely confirmed." | Severity and verification are two distinct dimensions. |
| "False positive just means clicking dismiss." | Needs evidence, reviewer, scope, and reopen conditions. |
| "Accepted risk and fixed are the same status." | Risk acceptance is a time-boxed governance decision; fixed requires verification. |
| "Any staging permits active DAST scanning." | Requires authorization, allowed operations, quotas, and impact isolation. |
| "SonarQube replaces CodeQL, Semgrep, and ZAP everywhere." | Choose tools by language, threat model, evidence source, and coverage. |
| "Every SonarQube edition supports identical PR analysis and metrics." | Editions, versions, services, and quality models differ. |
| "When scanners error often, bypass to protect schedules." | Bypasses need authorized exceptions; missing evidence never PASSES. |
| "More green PRs on dashboards proves safety." | Inspect coverage, confirmed issues, false positives, legacy risks, and failures. |

## 30. Acceptance checklist and summary

Before using **SonarQube Quality Gate** to block or allow merges/releases, check every question below.

### 30.1. Checklist for Project/CI Owners

| Check | Mark PASS only when |
| --- | --- |
| **SonarQube version/edition** | PR/branch/metric capabilities verified |
| **Correct project/commit** | Project key, revision, PR/base, and analysis ID match |
| **Quality Profile** | Security rule set matches languages, has owner |
| **New Code Definition** | Clear baseline, full SCM, changes audited |
| **Quality Gate conditions** | Policy-backed new-code and security conditions supported |
| **Coverage report** | Test job succeeded, report exists and matches source |
| **Required modules** | Source/analysis inventory covers mandatory modules |
| **Security issues** | Zero unaccepted blockers per policy |
| **Security Hotspots** | Contextual review with evidence, never equating reviewed with fixed |
| **Duplication/maintainability** | Conditions met or valid time-boxed exceptions |
| **Server task processing** | Analysis finished processing, gate matches revision |
| **CI merge protection** | Never grants merge on stale/unknown status |
| **Legacy security risk** | Confirmed critical issues governed separately |
| **Exclusions** | Source/coverage exclusions justified and reviewed |
| **Other security tests** | Semgrep/CodeQL/DAST/API controls pass when in scope |
| **Exception governance** | Clear owner, approver, evidence, and expiry |
| **Audit/reporting** | Conditions, metrics, diagnostics, finding outcomes, and timestamps retained |

### 30.2. Four-step operational loop

~~~text
STEP A: DEFINE
  Choose new-code baseline, threat model, owners, and supported conditions.

STEP B: MEASURE
  Run tests + coverage, scan exact source/commit,
  verify Quality Profile, server task, and query/rule coverage.

STEP C: DECIDE
  Enforce SonarQube gate and complementary security gates;
  FAIL/HOLD on missing data or security blockers.

STEP D: IMPROVE
  Fix vulnerabilities, regression test; manage legacy risk,
  refine profiles/tests, and monitor gate effectiveness.
~~~

### 30.3. Conclusion

A **strong SonarQube Quality Gate** requires a **valid New Code Definition**, **fit Quality Profile**, measurable conditions for **security, reliability, maintainability, coverage, and duplication**, plus accountable **Security Hotspot review** and vulnerability triage workflows.

*Clean as You Code* stops new debt from accumulating, yet is never a license to ignore **severe legacy vulnerabilities** or new risks exposed through legacy paths. Govern **new-code quality** and **overall product risk** independently. Mark PASS only when **the scanner ran cleanly, the server finished analyzing the exact revision, source/test coverage is valid, gate conditions pass, and mandatory external security checks are verified**.

Within **DEVSECOPS_SAST_DAST**, SonarQube helps uphold new-code quality and security; **Semgrep and CodeQL** supplement rule/dataflow analysis, while **OWASP ZAP and authenticated API tests** verify running application behavior. Only combining these layers, governing exceptions transparently, and protecting pipelines from fake-clean reports yields a **trustworthy quality gate for CI/CD decisions**.
