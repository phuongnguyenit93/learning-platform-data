# Managing Rule Versions, Ownership, and Change Workflows

## 1. Why Must SAST Rule Sets Be Governed Like Source Code?

In the **DEVSECOPS_SAST_DAST** module, **Semgrep** and **CodeQL** detect vulnerability indicators in source code using configured rules or queries. Once SAST runs inside CI/CD, the rule set becomes part of quality and security enforcement: editing a single rule can shift alert volume, triage priorities, and whether pull requests proceed or fail.

For example, a SQL injection rule may miss new variants if sources/sinks are modeled too narrowly. Conversely, broadening sources without testing can falsely flag hundreds of parameterized queries. Raising severity from WARNING to ERROR can flip previously green pipelines red even when application code did not change.

**A rule set is a versioned product with owners, tests, approval records, and rollback plans.** Simply dropping YAML files or queries into a repository is not enough for reliable operations.

Objectives of this lesson in the **SAST Rules** chapter:

1. Separate versions of **tools**, **rule packs**, **individual rules**, **query packs**, **activation configs**, and **baselines**.
2. Establish ownership, reviewers, and approval authority for rule changes.
3. Organize the lifecycle: propose → author → test → assess impact → release → monitor → roll back.
4. Build test suites containing **true positive**, **false positive**, safe examples, and cross-framework variants.
5. Roll out Semgrep/CodeQL updates in CI/CD under control; distinguish scanner failures from security findings.
6. Manage exceptions, severity changes, rule IDs, remediation docs, and quality metrics.

## 2. Version Layers Requiring Separate Management

A SAST outcome depends on more than the code under scan. It also depends on the engine, rules, analysis libraries, file scope, and runtime flags:

~~~mermaid
flowchart TD
    A["Application code commit"] --> R["SAST execution"]
    B["Scanner / CodeQL CLI version"] --> R
    C["Rule pack / query pack + lockfile"] --> R
    D["Config: include, exclude, severity, options"] --> R
    E["Language, build, framework, dependencies"] --> R
    R --> F["Findings, traces, SARIF/JSON"]
    F --> G["Baseline, triage, exceptions, and policy gate"]
~~~

| Component | Example | Why Track Version / Provenance? |
| --- | --- | --- |
| **Scanner engine** | Semgrep CLI/engine, CodeQL CLI | Parsers, dataflow, and analysis behavior change across versions |
| **Rule/query** | Semgrep rule ID, CodeQL query ID | Defines detection logic, source/sink patterns, and fix guidance |
| **Rule pack / query suite** | Rules grouped by language and risk | One release may add, delete, or modify many rules simultaneously |
| **Rule dependencies** | Semgrep registry rules, CodeQL library/query-pack deps | External changes alter scan results even when app code is unchanged |
| **Activation config** | Path filters, excludes, severities, rule selection | Scope shifts alter finding counts without editing rules |
| **Build/extraction** | CodeQL database, Java/TypeScript build commands | Databases missing modules cause false negatives |
| **Baseline/triage** | Verified findings, suppressions | Separates legacy debt, false alarms, and newly introduced issues |
| **CI/CD gate** | Policy failing builds on new findings | Governs pipeline behavior independently of whether rules emit alerts |

A scan run can be uniquely identified via a record:

~~~text
repository: shop-monorepo
commit: 7ab12cd                 # illustrative
scanner: Semgrep
scanner_version: <approved-version>
ruleset: org-sast/1.4.2
ruleset_commit: <immutable-commit>
scope: services/orders + packages/common-auth
config_hash: <sha256-of-effective-config>
result: 3 findings, 0 scanner errors
policy: gate-high-confidence-new-findings/v2
~~~

This is an **illustrative metadata template**, not a format automatically enforced by Semgrep. Replace placeholders with real observed values from the run; never fabricate unmeasured versions or counts.

**Reproducibility** means knowing the exact code, tools, rules, dependencies, and configuration used. Recording only "ran Semgrep on main" rarely explains why two scans differed.

## 3. Versioning Individual Rules and Whole Rule Sets

### 3.1. A Rule ID Is an Identifier, Not a Random Serial Number

Example rule IDs:

~~~text
org.python.subprocess-shell-true
org.java.sql-concatenation
org.javascript.dom-innerhtml-untrusted
~~~

Identifiers must be **stable**, namespaced, and descriptive of specific intent. Never reuse a retired rule's ID for a completely different flaw type: doing so breaks historical reporting, suppressions, and metrics.

When modifying a rule:

- **Tweaking messages/guidance** while keeping detection intent: usually keep the ID.
- **Fixing false positives or adding variants** within the same risk class: usually keep the ID, bump the rule-set version, and update the changelog.
- **Fundamentally changing conditions, sources/sinks, or risk nature**: evaluate creating a new rule ID and marking the old rule superseded.
- **Splitting one rule into several**: plan state migration, old-to-new ID mapping, and baseline/suppression updates.
- **Merging rules**: preserve traceability so reviewers do not mistake "disappeared" findings for fixed bugs.

Tools do not always require per-rule version fields. Teams can manage **rule-set versions via immutable tags/commits**, paired with changelogs mapping internal rule IDs.

### 3.2. Pragmatic Versioning Conventions

Teams may adopt **Semantic Versioning** for internal rule sets after defining what "compatibility" means for CI pipelines:

| Version Bump | Example | Reference Convention |
| --- | --- | --- |
| **MAJOR** | 1.x → 2.0.0 | Breaking config/schema changes, rule ID changes, gate contract changes, or broad blocking shifts |
| **MINOR** | 1.3.x → 1.4.0 | New detection capabilities or rules rolled out under controlled process |
| **PATCH** | 1.4.1 → 1.4.2 | Metadata fixes, minor precision gains, noise reduction without major contract shifts |

This is a **team convention**, not a mandatory Semgrep/CodeQL standard. A code-wise "patch" can still emit many new alerts; classify releases by **impact on rule consumers** and gates.

Alongside versions, track **maturity**:

- **experimental**: under research, dry-run testing only, never used for blocking.
- **candidate**: tested and measured on representative repos; has an alert triage owner.
- **stable**: approved with clear response playbooks and eligible for policy gates.
- **deprecated**: retained for compatibility with replacement guidance and sunset date.
- **retired**: deactivated; historical outputs and retirement rationale remain archived.

Maturity is not severity: an experimental rule may target a critical flaw while lacking enough validation to block CI safely.

## 4. Defining Roles and Ownership

A multi-service rule set requires multiple roles collaborating, yet **each decision still needs one final accountable owner**.

| Role | Practical Responsibility |
| --- | --- |
| **Rule owner** | Understands rule logic, maintains tests, explains alerts, manages versions, and proposes maturity promotions |
| **Security reviewer** | Audits threat model, sources/sinks/sanitizers, CWEs, accuracy, and security impact |
| **Language/framework reviewer** | Verifies real Java, Python, JS APIs against frameworks and drivers in use |
| **Developer/service owner** | Evaluates alerts on real code, fix feasibility, pipeline impact, and FP feedback |
| **CI/platform maintainer** | Manages runners, permissions, approved rule packs, caches, reporting, and rollbacks |
| **Release approver** | Signs off on rule expansions or stricter gate levels per organizational policy |

Reference RACI model:

| Activity | Rule Owner | Security Reviewer | Service Owner | CI/Platform | Release Approver |
| --- | --- | --- | --- | --- | --- |
| Write and update rules | **R** | C | C | I | I |
| Positive/negative testing | **R** | **A** | C | I | I |
| Impact assessment on real repos | **R** | C | **A** | C | I |
| Modify release gate | C | C | C | **R** | **A** |
| Roll back faulty rule release | **R** | C | I | **R** | **A** per policy |
| Review exceptions / suppressions | C | **A** | **R** | I | I |

**R** = Responsible; **A** = Accountable / final approval; **C** = Consulted; **I** = Informed. In small teams, one person may hold multiple hats, yet rule authors must not self-approve changes that block all pipelines without independent review.

Internal metadata can live in a **separate manifest** without altering tool-parsed YAML schemas:

~~~yaml
# security/rules-manifest.yml -- illustrative internal schema
rules:
  - id: org.python.subprocess-shell-true
    owner_team: appsec
    technical_reviewers: [python-platform, appsec-review]
    languages: [python]
    category: command-injection-review
    severity: WARNING
    maturity: candidate
    test_directory: security/rule-tests/python-shell
    documentation: security/docs/subprocess-shell-true.md
    introduced_in: "1.4.0"
    rollout: observe
~~~

This manifest **only helps if organizational CI/scripts validate and enforce it**; Semgrep and CodeQL do not natively interpret owner_team, maturity, or rollout. Git CODEOWNERS can require review on rule paths and manifests, though CODEOWNERS alone does not verify technical accuracy.

## 5. Organizing Rules in Repositories

Illustrative directory layout:

~~~text
security/
├── sast/
│   ├── semgrep/
│   │   ├── python/
│   │   │   └── subprocess-shell.yml
│   │   ├── java/
│   │   └── javascript/
│   ├── codeql/
│   │   ├── python-queries/
│   │   │   ├── qlpack.yml
│   │   │   └── ...
│   │   └── java-queries/
│   ├── rule-tests/
│   │   ├── positive/
│   │   └── negative/
│   ├── rules-manifest.yml
│   ├── changelog.md
│   ├── baseline/
│   └── docs/
└── ci/
    └── sast-policy.yml
~~~

This is a **proposed layout**, not pre-existing files in this module. Actual directories should match how your tools discover rules and tests. Anyone updating a rule should easily locate:

1. Where the rule/query lives and which releases include it.
2. Which test files prove it catches real flaws and spares safe code.
3. Who owns the rule, approves edits, and receives service-team feedback.
4. Whether the rule runs in observe mode or can block PRs.
5. Where verification, remediation, and exception docs live.
6. Which tag/commit restores the previous version.

If rules live in a dedicated repository, consuming services should pin **approved immutable releases/tags or commits**. Inside a monorepo, separate rule commits from app commits and never let unreviewed "latest" pulls shift CI behavior silently.

## 6. Classifying the Impact of a Change

Not every PR modifying rules carries equal risk.

| Change Type | Example | Required Checks / Risks |
| --- | --- | --- |
| **Metadata** | Edit description, CWE link, remediation advice | Ensure no accidental syntax or severity changes |
| **Detection logic** | Add patterns, taint sources, or sinks | May generate new findings or expand false positives |
| **Sanitizer/model** | Mark a function as cleaning taint | Risks **false negatives** if sanitizer is overbroad |
| **Severity/confidence** | WARNING → ERROR | Changes triage priority and pipeline blocking behavior |
| **Scope** | Add languages, paths, modules, frameworks | Increases compute load and surfaces alerts in new code |
| **Rule disable/retirement** | Disable a noisy rule | May lose detection of genuine vulnerabilities |
| **Engine/query pack upgrade** | Bump Semgrep CLI, CodeQL CLI/libraries | Parsers, traces, results, and runtime can shift |
| **Gate policy** | Block all new high findings | Directly impacts release velocity |

Changes that **reduce alerts** deserve just as much scrutiny as changes that **increase alerts**, since silent misses can be worse. Marking `validateNonEmpty` as a SQL injection sanitizer can mute real bugs while untrusted input still enters SQL syntax.

**Never lower severity merely to turn pipelines green.** Tool severity reflects technical rule classification; remediation priority also depends on exposure, reachability, affected data, and business context. If a finding is wrong, fix the rule or apply a narrow evidenced suppression.

## 7. Standard Change Workflow

~~~mermaid
flowchart TD
    A["Rule proposal / bug report"] --> B["Confirm goal and owner"]
    B --> C["Write rule, tests, and docs"]
    C --> D["Validate syntax + positive/negative tests"]
    D --> E{"Meets criteria?"}
    E -->|No| C
    E -->|Yes| F["Security review + stack review"]
    F --> G["Run diff scan on representative repos"]
    G --> H{"Impact acceptable?"}
    H -->|No| C
    H -->|Yes| I["Release candidate / observe"]
    I --> J["Approve activation or gate"]
    J --> K["Publish immutable version"]
    K --> L["Monitor FP/FN, coverage, scan health"]
    L --> M{"Abnormal behavior?"}
    M -->|Yes| N["Roll back or narrow scope per policy"]
    M -->|No| O["Maintain and audit periodically"]
~~~

### Step 1 — Open a Request with Clear Objectives

A change proposal should specify: **risk class/CWE**, languages and frameworks, sources/sinks or patterns, vulnerable code examples, safe scenarios, why current rules fall short, and target service scope. When fixing false positives, attach **original findings and code evidence** justifying the FP.

Short proposal template:

~~~text
Title: Detect Python subprocess.run(..., shell=True) for review
Risk: Shell invocation may interpret uncontrolled input
Rule ID: org.python.subprocess-shell-true
Owner: AppSec
Scope: Python services
Expected: Report calls using shell=True
Out of scope: Not a complete command-injection proof
Proposed maturity: candidate (observe)
Acceptance: Detect known positive, pass negative examples,
            classify new findings from representative repos
~~~

### Step 2 — Choose Detection Mechanism and Limits

Decide between **pattern matching**, **taint analysis**, **control/data flow**, or API/config checks. Using taint mode does not automatically raise accuracy if sources/sinks/sanitizers are poorly modeled. Explicitly document **what the rule asserts**:

- "An API call worth reviewing exists" differs from "an exploitable vulnerability is proven."
- "Untrusted value reaches a shell string" differs from "data enters an API with a safe argument array."
- "Unescaped HTML reaches a sink" depends on text node, attribute, JavaScript, or markup context.
- "Request ID enters a parameterized query" may be safe for SQL injection while still needing object-level authorization; never conflate risk classes.

### Step 3 — Write Tests Before or Alongside the Rule

Prepare at minimum:

| Test Group | Content |
| --- | --- |
| **Positive** | Code genuinely containing the risky pattern the rule targets |
| **Negative** | Valid code with structurally similar shapes that remain safe |
| **Boundary** | Empty cases, aliases, wrappers, multiline calls, options, nested expressions |
| **Framework variants** | All APIs/languages/frameworks listed as supported |
| **Regression FP** | Previously false-alerted snippets verified safe |
| **Regression FN** | Previously missed vulnerability snippets |
| **Performance** | Large files, multi-module repos within allowed time and memory |
| **Metadata** | Unique rule ID, severity, message, CWE/references, valid owner |

A handful of tests cannot prove perfection; yet without negatives, rules flag everything indiscriminately, and without positives, sanitizer edits silently break detection.

### Step 4 — Independent Review and Impact Assessment

Reviewers check rule code, tests, FP/FN evidence, docs, severity, impacted repositories, scanner/query-pack versions, and gate behavior. Run both the **current version** and **proposed version** on **the exact same commit, file set, and environment** to isolate rule effects from app code changes.

Record results:

~~~text
Candidate: org-sast/1.5.0-rc.1
Baseline:  org-sast/1.4.2
Code commit: <same-commit>
Engine: <same-approved-scanner-version>
Repositories: <approved-representative-set>
New findings: <measured>
Resolved findings: <measured>
Potential false positives reviewed: <measured>
Scan runtime and memory change: <measured>
Decision: candidate / revise / reject
~~~

These fields form a **report template**, not real metrics. Disappeared findings may signal a better model—or a broken rule, failed build/extraction, or shrunk scope. Always verify **scan health and coverage**.

### Step 5 — Staged Approval and Release

Release initially in **observe** mode with assigned triage owners and TP/FP tracking. Later promote **candidate → stable** and selectively enable gates on new findings. Never promote uncalibrated rules straight to global merge blockers.

When releasing, publish **immutable tags/commits**, changelogs, version manifests, rule test results, and rollout/rollback docs so CI fetches exact versions reliably even if upstream registries change.

## 8. Semgrep Example: Writing, Testing, and Managing a Small Rule

Consider a rule detecting Python **subprocess.run** shell calls:

~~~yaml
# Example file security/sast/semgrep/python/subprocess-shell.yml
rules:
  - id: org.python.subprocess-shell-true
    languages: [python]
    severity: WARNING
    message: "Review subprocess.run with shell=True; avoid shell interpretation."
    pattern: subprocess.run(..., shell=True, ...)
~~~

This rule spots an **API pattern needing review**; it **does not prove input causes exploitable command injection**. Calls with constant strings still trigger intentionally as part of a pattern rule's design. To trace untrusted input flows, author a source/sink taint rule instead.

In the rule's dedicated Python test file, mark expectations with Semgrep annotations:

~~~python
import subprocess

# ruleid: org.python.subprocess-shell-true
subprocess.run("echo demo", shell=True, check=True)

# ok: org.python.subprocess-shell-true
subprocess.run(["echo", "demo"], check=True)

# ok: org.python.subprocess-shell-true
subprocess.run(["echo", "demo"], shell=False, check=True)
~~~

Test using an installed Semgrep CLI at your **team-approved version**:

~~~bash
# Scan Python test samples with the custom rule.
semgrep scan --config security/sast/semgrep/python/subprocess-shell.yml security/rule-tests/python/

# Run rule test mode; fixture layout/syntax must match your CLI version.
semgrep scan --test --config security/sast/semgrep/python/
~~~

For annotation-based testing, arrange rules and fixtures according to **your Semgrep version's test conventions**; paths above are illustrative templates to adapt to real directory trees. Save test outputs and update tests whenever detection scope changes.

### 8.1. Why Are Negative Tests Trickier Than They Look?

A call to **subprocess.run** with **shell=False** must be distinguished from **shell=True**. Yet other flaws can still linger if command arguments are unsafe. Thus, a negative here asserts only **"the shell=True rule must not fire,"** not that the snippet is safe against every injection vector.

Likewise, a Semgrep SQL injection rule must not treat a function named **sanitize** as a barrier without inspecting its implementation. A **source → sink** rule using a bad sanitizer creates false negatives—often worse than noisy pattern alerts.

### 8.2. What Must a Rule-Change PR Update?

- Rule YAML, keeping ID when intent stays constant or recording migration mappings when changed.
- Positive/negative/regression test suites and verified CLI version.
- Manifest owner, maturity, severity, and languages/scope.
- Changelog detailing newly covered or removed detection conditions.
- Diff report on representative repositories with assigned triage owners for new alerts.
- Rollout plan for observe, gating, exceptions, and rollback.

## 9. CodeQL: Managing Queries, Library Models, and Query Packs

In **CodeQL**, units of change include:

1. **`.ql` queries** detecting security issues.
2. **Libraries/models** describing sources, sinks, data-flow summaries, or sanitizers.
3. **Query suites/configs** selecting which queries run.
4. **Query packs** identified by name and version, with dependencies on other packs.
5. **CodeQL CLI and databases** extracted from specific builds.

Distinguish two scopes of change:

| Change | Example Impact |
| --- | --- |
| Editing a query matching one specific API | Alters a single finding group |
| Editing a shared library API model | Affects multiple data-flow queries across services |
| Upgrading query pack dependencies | Shifts analysis libraries, types, and traces |
| Changing query suites | Adds or disables entire detection categories |
| Altering build / database extraction commands | Changes analyzed code coverage even if queries stay identical |

Conceptual CodeQL pack metadata example:

~~~yaml
# Example qlpack.yml with illustrative name and version
name: example-org/python-security-queries
version: 1.4.0
~~~

Real packs require declared dependencies and layouts matching your pack type and CodeQL version; **never treat two illustrative lines as a complete runnable security pack**. Track actual lockfiles/dependencies to prevent unintended drift. On release, synchronize pack version, tests, and CI query selection.

**CodeQL testing** requires test cases with explicit expected results using your version's query test runner, e.g., **codeql test run** in a prepared environment. When modifying **data extensions/models** shared across queries, run the full related regression suite rather than testing only one newly added query.

**Never rely on zero findings as your sole test.** A query finishing with zero findings may mean clean code—or that fixtures/build extraction omitted target sources from the database or failed to load model dependencies.

### 9.1. Version Pinning and Dependency Controls

For both Semgrep and CodeQL:

- Pin reproducible engine, query pack, and rule pack versions—preferring **immutable releases, tags, commits, or digests** per your infrastructure.
- Declare dependency versions or lockfiles; review dependency bumps like rule edits.
- Never fetch unvetted "latest" directly inside merge-blocking jobs.
- Test engine upgrades against historical corpora before rolling out to production CI.
- Run rules/queries only from trusted sources; enforce write permissions and pack publishing controls.

Untrusted CodeQL packs and external rules/configs form part of your **software supply chain**. Restrict runner privileges, credentials, network egress, and artifacts; never let untrusted PR scan jobs publish results or read unnecessary secrets.

## 10. Risk-Tiered Approval Rules

Set approval gates proportional to change impact:

| Change Category | Suggested Minimum Review | Rollout Path |
| --- | --- | --- |
| Typos / docs only | Rule owner + syntax check | Patch release |
| New pattern or tests keeping same goal | Rule owner + security/stack review | Test + observe before gating |
| Editing taint sources/sinks/sanitizers | Security reviewer + framework owner | Expanded regressions, measure FP/FN |
| Changing severity, scope, or enabling blocking | Security owner + service/CI owner + release approver | Impact analysis, comms, phased rollout |
| Removing/disabling a stable rule | Security owner + release approver | Document rationale, replacements, monitoring plan |
| Major engine/query pack upgrade | Security + CI/platform + service reps | Canary, benchmark, explicit rollback plan |

This is a **reference framework for teams to tailor**, not a legal mandate or rigid tool rule. Crucially, changes capable of breaking builds or dropping detection must never reach CI via an unreviewed file merge.

### 10.1. Rule-Change Pull Request Template

~~~text
Problem:
  Current rule misses Flask input passed through wrapper X.
Change:
  Extend source model to wrapper X; keep rule ID.
Scope:
  Python API services.
Tests:
  4 positive, 6 negative, 2 false-positive regressions.
Baseline comparison:
  Same code commits and scanner version; attach diff report.
New alerts:
  Triage owner, expected volume, non-blocking trial period.
Policy:
  Stay at candidate/observe until sign-off.
Rollback:
  Restore org-sast release 1.4.2 via pinned version.
Review:
  Rule owner + Python maintainer + AppSec.
~~~

Test counts and versions in the template illustrate PR structure only; replace with actual measured results.

## 11. Measuring Rule Quality Before Enabling Gates

| Metric | Meaning | Usage Caveat |
| --- | --- | --- |
| **True positives (TP)** | Findings verified as real issues | Account for environment context and threat type |
| **False positives (FP)** | Findings proven erroneous | Never label FP solely because reproduction failed |
| **False negatives (FN)** | Real issues missed by the rule | Usually discovered via regressions, reviews, and other tests |
| **Precision** | TP / (TP + FP) on evaluated findings | Do not extrapolate repo-wide precision from easy samples |
| **Recall** | TP / (TP + FN) on known issues | Real-world FNs are hard to enumerate exhaustively |
| **Runtime/CPU/RAM** | Resource cost per scan | Benchmark on representative repos and stabilize performance |
| **Coverage** | Valid modules/files/languages analyzed | Low alerts do not equal high quality if scope shrunk |
| **Triage latency** | Time from alert to resolution | Excessive noise slows response capacity |
| **Remediation rate** | Share of findings fixed and re-verified | Indicates whether rules drive real security gains |

Suppose an expert-labeled corpus has 20 real flaws; a rule catches 15 real flaws, emits 5 false alerts, and misses 5 real flaws:

~~~text
Precision = 15 / (15 + 5) = 75%
Recall    = 15 / (15 + 5) = 75%
~~~

This is a **calculation on a hypothetical corpus**, not a universal Semgrep/CodeQL benchmark. Real projects rarely know all false negatives; report labeling methods and coverage explicitly rather than claiming absolute recall.

Also watch closely: **"fewer alerts" can be a bad sign** if rules were disabled, builds dropped code, or sanitizers grew overbroad. Every release must include **scan health, file coverage, and positive regression pass rates**, not just finding histograms.

## 12. Managing False Alarms, Exceptions, and Baselines

A **false positive** is a technical conclusion that the rule flagged code not constituting the described flaw. **Risk acceptance** is choosing to accept a real risk within a bounded scope/timeframe—never label it FP. **Suppression** hides or mutes an alert and requires explicit justification.

| Action | When Appropriate | Evidence |
| --- | --- | --- |
| Fix rule | Repeated FPs from flawed detection/model logic | Positive/negative tests and finding diffs |
| Fix code | Valid finding with removable root cause | Fix PR, regression test, rescan |
| Narrow suppression | Specific edge case reviewed and confirmed | Rule ID, file/line, owner, rationale, review date |
| Risk acceptance | Real risk unfixable within current window | Approver, asset, mitigations, expiration date |
| Retire rule | Obsolete rule or replaced by verified successor | Changelog, mapping, impact metrics |

Never bulk-baseline **all existing findings** without inspection. Baselines help focus on new findings while leaving legacy debt in a tracked remediation backlog. When changing rule IDs or fingerprint formulas, design a **migration** so old issues neither flood dashboards as "new" nor vanish silently.

Minimum exception record:

~~~text
rule_id: org.python.subprocess-shell-true
repository: <repo>
file_and_location: <path:line>
status: false-positive | accepted-risk
reason: <technical evidence or approved risk rationale>
owner: <team>
reviewer: <authorized reviewer>
created_at: <date>
expires_at: <date>
linked_issue: <issue-id>
~~~

Avoid repository-wide suppressions simply because one service generates high alert counts. If a rule is broadly noisy, file an issue with the rule owner, tune tests, and re-release under control.

## 13. Integrating Rule Changes into CI/CD

Separate **the pipeline testing the ruleset itself** from **pipelines applying rules to application code**.

~~~mermaid
flowchart LR
    A["PR editing rule/query"] --> B["Lint + schema + unit/regression tests"]
    B --> C["Diff scan on representative repos"]
    C --> D["Security/stack review"]
    D --> E["Tag release candidate"]
    E --> F["Observe/canary"]
    F --> G["Approve stable release"]
    G --> H["Apps pin ruleset version"]
    H --> I["App SAST PR/main + gate + triage"]
~~~

### 13.1. Rule-Testing Pipeline

Practical steps:

1. Validate YAML/query syntax, check for **duplicate IDs**, missing metadata, or nonexistent owners.
2. Run positive/negative tests, regression suites, and model/pack dependency tests.
3. Scan representative projects at **the exact same code commit**, diffing old vs. new versions.
4. Check runtime, skipped files, scanner errors, and coverage deltas.
5. Verify docs, rule IDs, severities, CWEs, release notes, and approvals.
6. Publish artifacts enabling reviewers to inspect **added findings, vanished findings, and causes**.

### 13.2. Rule-Consuming Pipeline

When application teams consume an approved ruleset:

- Pin **the selected version**; never default to unvetted latest builds.
- Record **tool/ruleset versions**, code commit, scan scope, and exit status in reports.
- Run Semgrep/CodeQL matching project languages and builds; store JSON/SARIF with restricted access.
- Distinguish **gate-violating findings**, **scanner failures**, **zero findings**, **unscanned modules**, and **time-bound exceptions**.
- Apply selective risk-based blocking on new findings while tracking legacy debt via clear baselines.
- Upgrade rulesets via reviewed PRs, keeping quick rollback to the prior release ready.

**Conceptual** pipeline outline, not syntax for any specific CI engine:

~~~yaml
rule_change_pipeline:
  - validate_rule_syntax_and_metadata
  - run_positive_negative_regressions
  - compare_against_previous_release
  - review_new_and_disappeared_findings
  - approve_candidate
  - publish_immutable_release

application_pipeline:
  ruleset_ref: org-sast/1.4.2
  steps:
    - scan_with_approved_version
    - check_scan_health_and_coverage
    - compare_new_findings_with_baseline
    - apply_security_gate
    - upload_sanitized_reports
~~~

This YAML is a **responsibility map**. Translate it into valid syntax for GitHub Actions, GitLab CI, Jenkins, or your CI platform with real execution steps. Merely writing `ruleset_ref` in an illustrative config **does not automatically pin** Semgrep registry rules or CodeQL packs.

### 13.3. Preventing Supply-Chain Compromises and Data Leaks

- Runners executing untrusted PR code or external rules/queries must enforce **least privilege**.
- Never expose production secrets in rule-testing jobs modifiable by untrusted contributors.
- Control network egress and fetched dependencies; use internal caches/registries where required.
- Keep tokens, credentials, PII, and sensitive source code out of public artifacts.
- Enforce timeouts, memory caps, and artifact integrity checks.
- Do not let report-upload failures hide scanner failures—and never mark pipelines passing if scans fail to complete.

## 14. Rolling Out and Rolling Back a Noisy Release

Suppose release **1.5.0** adds a new SSRF taint rule that floods HTTP client wrappers with alerts. Instead of disabling all SAST:

1. **Freeze comparison state:** capture commit, engine/ruleset versions, scan logs, and alert list.
2. **Triage representative samples:** inspect whether wrappers enforce host/redirect allowlists; separate TP, FP, and insufficient data.
3. **Isolate the culprit rule:** pinpoint whether errors stem from source, sink, sanitizer, severity, or scope models.
4. **Mitigate impact:** downgrade to observe, narrow scope with documented approval, or roll back **ruleset version** to the last tested release.
5. **Add regression tests:** capture observed TP/FP cases, fix the rule, and review.
6. **Ship the fix:** publish a new version with changelog and diff report; re-enable in stages.
7. **Verify no collateral coverage loss:** scan health must confirm stable rules continue running normally.

Rollbacks need an **exact target version and pre-tested execution steps**. Reverting a rulepack does not patch real vulnerabilities in app code—it restores detection/gate behavior to a known state. Any critical TPs spotted before rollback must remain tracked and fixed rather than vanishing from backlogs.

A proper rollback also preserves an audit log: requester, rationale, timestamp, from/to versions, affected services, potentially masked new findings, and target re-evaluation date.

## 15. Long-Term Monitoring and Periodic Maintenance

| Activity | Suggested Cadence | Output |
| --- | --- | --- |
| Review new rules and user-reported FP/FN | As triage/feedback arrives | Issues, regression tests, and owners |
| Audit expiring exceptions | Per policy schedule | Approved renewals, code fixes, or removed suppressions |
| Check new scanner, dependency, and pack releases | Scheduled maintenance | Upgrade proposals with diff metrics |
| Run full scans on representative repos | Periodically and pre-major release | Trends, coverage, runtime, skip reasons |
| Inventory unowned or unused rules | Quarterly or post-org changes | Reassign, retire, or add tests |
| Re-assess severity and maturity | Upon new evidence or threat-model shifts | Updated manifests, changelogs, gate policies |

**Operational quality** is not measured by rule count or alert volume. A smaller rule set with high precision, clear coverage, active owners, and actionable remediation beats a massive unmaintained catalog.

Within the same DevSecOps program, coordinate with **DAST**: flaws uncovered by ZAP or runtime tests that SAST missed generate **new regression cases** for rule authors. Conversely, SAST findings needing runtime proof can be tested on authorized staging/lab setups using controlled data and accounts. SAST and DAST provide complementary evidence without replacing rule governance.

## 16. Practice Exercise: Safely Releasing a New Rule

**Scenario:** You are an AppSec member managing Semgrep rules for Python services. The team wants to trial a rule flagging **subprocess.run(..., shell=True)** in observe mode first.

Execute in an authorized lab repository or practice branch:

1. **Set ID and owner.** Pick a namespaced rule ID, document detection goal, language, and reviewer.
2. **Create rule and tests.** Use the rule in section 8; author at least two distinct positive/negative cases, including an argument-array call with shell=False.
3. **Run tests.** Validate syntax, annotations, and execution results on your designated Semgrep version.
4. **Run baseline comparison.** Scan the same commit of two representative lab projects with old/new rulesets; record finding deltas, runtime, and file coverage.
5. **Triage alerts.** Verify at least one finding as either a real risky path or merely an API needing review; never assume every shell=True carries untrusted input.
6. **Review.** Have a Python specialist and security reviewer inspect the rule, negative cases, message, and severity.
7. **Publish candidate.** Create an immutable version/tag, changelog, and owner; keep observe mode enabled in lab app CI.
8. **Simulate rollback.** Intentionally trigger a false-positive scenario in lab; practice reverting to the approved version and verifying legacy rules still run.
9. **Report.** Document detected flaws, uncovered gaps, code fixes, and criteria to promote maturity.

### Acceptance Report Template

| Criterion | Minimum Evidence |
| --- | --- |
| Rule has an owner | ID, owner, reviewer, goal description, and scope |
| Reproducible version | Ruleset commit/tag, engine version, dependencies/configs |
| Tests pass | Positive, negative, and regression tests; zero parse errors |
| Quality review | TP/FP decisions, rationale, and approved edits |
| Impact comparison | Added/vanished findings, runtime, coverage on identical commit |
| Clear rollout | Candidate, observe, criteria for stable promotion and gates |
| Verified rollback | Target version, authorized operators, restoration log |
| Honest reporting | Scanner failures and coverage gaps never recorded as pass |

## 17. Self-Assessment Questions

**Question 1.** A release modifying only sanitizer recognition cuts alert counts by 40%. Can you immediately conclude the rule improved?

**Question 2.** Why record **engine version** alongside rule-set version when comparing two scan runs?

**Question 3.** A rule expands to a new Python repo that lacks a triage owner. Should pull-request blocking be turned on right away?

**Question 4.** A SQL injection finding is confirmed real, yet the team temporarily accepts the risk. Can it be classified false positive to hide it from reports?

**Question 5.** Why can renaming rule IDs just to "clean up" reports break baselines and exceptions?

**Question 6.** A pipeline pulls the latest rule set on every run while app code stays fixed. What explains today's results differing from yesterday's?

**Question 7.** A CodeQL job finishes cleanly, yet the database omits a critical service. Is that proof the service has zero findings?

**Answer hints:**

1. No. It may improve precision or introduce false negatives; inspect positive regressions, coverage, and rule diffs.
2. The engine determines parsers and dataflow models; identical rules can emit different results across engine versions.
3. Not yet. Establish owners, reviews, observe-mode metrics, and triage workflows before enabling blocking gates.
4. No. FP means the tool erred; risk acceptance means a real vulnerability is accepted under formal process and expiration.
5. IDs serve as keys linking findings, baselines, suppressions, and historical metrics; unmigrated renames fabricate "new" findings or orphan tracking.
6. Rulepack/query dependencies or engines drifted outside control; pin and record reproducible versions.
7. No. That is a coverage gap or extraction misconfiguration; fix extraction and rescan.

**Key takeaway:** Managing SAST rule sets is a continuous loop: **identification & ownership → version pinning → positive/negative testing → review & impact measurement → staged release → TP/FP/FN monitoring → rollback & improvement**. When wiring Semgrep/CodeQL into CI/CD, every rule change must carry evidence of **what it catches, what it might miss, and its operational impact on developers**.
