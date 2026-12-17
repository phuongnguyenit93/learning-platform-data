# Standardizing Shared Rules, Configuration Templates, and Operational Runbooks

## Lesson Objective and Place in the Adoption Roadmap

An organization has 12 development teams, 35 repositories, and three different security integrations. Team A runs Semgrep with its own custom rules, Team B enables CodeQL without managing query packs, and Team C runs OWASP ZAP on staging. After a month, the same SQL injection bug is flagged in Team A yet absent from Team B's report; one pipeline reports "pass" because the scanner failed to load its rules; and one ZAP run uses the wrong account and hits only the login page. Meanwhile, each team uses different severity labels and alert suppression practices.

**The problem is not merely a lack of tools.** The organization lacks a **shared operational contract**: which rules to run, which versions, which scope to scan, what constitutes a valid assessment, when to block a release, who may edit configurations, and what to do during incidents. Sustainable DevSecOps cannot scale by asking every team to copy three YAML files and hoping they stay identical.

This lesson belongs to the **Adoption Roadmap** chapter of the **DEVSECOPS_SAST_DAST** module. Per module scope, learners must **distinguish SAST from DAST, verify results, and apply Semgrep, CodeQL, and OWASP ZAP in CI/CD and real operations**. This lesson focuses on designing and governing **shared rules/queries, configuration templates/profiles, and operational runbooks/playbooks** so multiple teams apply consistent controls while respecting differences in languages, architectures, test permissions, and risk levels.

After completing this lesson, readers will be able to:

1. Define **minimum baseline templates** and **controlled exceptions** when scaling SAST/DAST across multiple teams.
2. Separate **rule/query detection**, **tool configuration**, **risk/gating policy**, **CI workflow**, and **operational procedures** to avoid mixing responsibilities.
3. Design a **rule catalog and versioned policy-as-code** with owners, metadata, tests, changelogs, approvals, and rollbacks.
4. Standardize at minimum a baseline of **Semgrep rules + fixtures**, a **CodeQL query/config profile**, and a **ZAP staging automation profile** with explicit version and safety bounds.
5. Define a **common data schema** covering scan quality, source/build/deployment provenance, normalized findings, reviewer verdicts, and exceptions.
6. Build reusable CI checks across **PRs, main, releases, and approved staging** without turning scanner outages into zero findings.
7. Author **runbooks** for onboarding, TP/FP/Unknown triage, scanner failures, authorized DAST, release risk decisions, and rollbacks.
8. Apply **controlled experimentation, shadow rollouts, metrics, maturity gates, and owner sign-offs** to roll out shared standards across many repositories.
9. Explain why **standardization does not mean one rigid policy for every system**, and why every exception must follow governance.

> **Scope and safety principles:** Service names, configurations, file trees, versions, metrics, and figures in this lesson are **illustrative**, not data from a real system. Blocks labeled *internal schema/pseudocode* must not be treated as directly runnable configurations for Semgrep, CodeQL, ZAP, or GitHub/GitLab CI. For blocks resembling product syntax, verify **tool version, engine, add-ons, plan/license, API, and runner environment**. DAST must run only on authorized assets under **Rules of Engagement (ROE)**, favoring isolated staging/fixtures without real customer accounts or data. Never escalate scan depth, active payloads, or CI permissions simply because an example config exists.

## 1. Why Standardization Is a Prerequisite for Scaling DevSecOps

### 1.1. Three States of a Security Program

| Stage | Symptoms | Limitations |
| --- | --- | --- |
| **Ad hoc** | Each repo installs scanners and picks its own rules | Unknown coverage, inconsistent policies, hard to maintain |
| **Templated via copy-paste** | Copy-pasting workflows and ignore rules across repos | Drift when one team edits, missing ownership/versioning |
| **Centrally governed with scale** | Approved templates/rulepacks, version pins, exceptions, evidence, runbooks | Requires governance and capacity to sustain |

The destination is **a system with explainable and reproducible decisions**: why a PR was blocked, which code was scanned, which rules/queries ran, who verified the results, and why an exception was granted.

### 1.2. What Makes a Good "Shared Standard"?

- **Strong enough:** always includes baseline checks for trust boundaries and security-sensitive source.
- **Clear enough:** tool owners, service owners, and risk approvers know what to do.
- **Flexible enough:** Java/Spring differs from a JavaScript SPA; authenticated APIs differ from static sites.
- **Verifiable:** every rule has fixtures, every scan has a quality contract, and every pipeline has failure tests.
- **Maintainable:** configs carry versions, changelogs, deprecation notices, and rollbacks.
- **Auditable:** results bind to source revisions, rule revisions, and decision owners.
- **Safe:** scan permissions, CI tokens, report retention, and DAST ROE stay under governance.

**Standardization does not mean** forcing the exact same YAML or scan schedule onto every repository.

### 1.3. Eight Common Anti-Patterns

1. "Copy the file from our best repo" without pinning versions or managing updates.
2. A shared `.semgrepignore` silently hiding sensitive source without review.
3. "Just make sure Semgrep exits 0" even when rulesets failed to load or missed source files.
4. CodeQL database misses a module, alert count drops, and someone calls it progress.
5. ZAP baseline fails to log in yet reports "protected API clean."
6. Severity mappings change simultaneously with a rulepack without recording a revision.
7. Suppressions stay valid indefinitely with no owner or rationale.
8. A runbook consists solely of "ask the security team" when a scanner breaks right before release.

### 1.4. How Is Standardization Measured?

Example **internal** targets: percentage of repositories on a reviewed baseline, percentage of required scans passing validity checks, time to onboard a service, count of unapproved config drifts, waiver age, critical TP regressions caught before rule upgrades, and scanner recovery time. Measure these KPIs against **planned obligations and scope**, not merely successful job counts.

## 2. Separating Five Layers of Responsibility Instead of One Monolithic YAML

### 2.1. Reference Architecture

~~~mermaid
flowchart TD
    A["Security standards and ownership"] --> B["Rule/query catalog"]
    A --> C["Profiles and tool configuration"]
    A --> D["Risk and release policies"]
    B --> E["Reusable CI checks / controlled runners"]
    C --> E
    D --> F["Quality and security gate evaluator"]
    E --> G["Versioned raw reports + diagnostics"]
    G --> H["Normalizer + finding registry"]
    H --> F
    F --> I["PR/release decision + audit"]
    G --> J["Operations runbooks + triage"]
    H --> J
    J --> K["Fix verification / rule tuning"]
    K --> B
~~~

### 2.2. Each Layer Answers One Question

| Layer | Question | Example Artifact |
| --- | --- | --- |
| **Rule/query** | Which behavior or code pattern should we detect? | Semgrep rule, CodeQL query pack |
| **Tool profile** | In which mode and scope should it run? | Language/build, ZAP context, scan budget |
| **Security/risk policy** | Which findings require review, blocking, or acceptance? | Severity mapping, SLAs, release gates |
| **Execution template** | When does it run, with what permissions, and how is evidence stored? | CI workflow, runner image, SARIF export |
| **Runbook** | What do we do on alerts, tool failures, or expired waivers? | Triage, rollback, incident escalation |

Crucially, **tuning a rule to cut false positives** and **changing a severity threshold to raise PR pass rates** are completely different changes; review and measure them independently.

### 2.3. Source of Truth vs. Consumers

Each rule, query, and policy should have **one governed source of truth** (a canonical approved revision). Repositories pin immutable versions rather than forking arbitrarily. Specialized projects can use explicitly defined **extension and exception mechanisms**.

Conceptually:

~~~text
Approved central revisions
    ├── Semgrep catalog + tested rule packs
    ├── CodeQL config/query pack references
    ├── ZAP staging profiles + allowed ROE constraints
    ├── Gate/exception policy with schema and tests
    └── SOP/runbooks + ownership + change log
              ↓
Consumers: API repo / frontend repo / monorepo / release CI
              ↓
Version-pinned scan evidence and policy decision
~~~

This is a **reference diagram**, not a requirement to create extra files outside your assigned scope.

### 2.4. Standardize Inputs, Keep Outputs Distinct

Never collapse all results into a single `total_vulnerabilities` number:

- Semgrep/CodeQL: source/code/build coverage and static candidates.
- ZAP: observed routes, authenticated contexts, and runtime findings within ROE.
- CI quality: scanner execution, completeness, and report freshness.
- Reviewer: TP/FP/Unknown verdicts and canonical cases.
- Governance: risk acceptances, waivers, expiries, and release decisions.

A source finding may share a root cause with runtime evidence, yet **never double-count** remediation cases or pretend two tools cover the exact same surface.

## 3. Building an Asset Inventory and Capability Matrix Before Distributing Templates

### 3.1. What Belongs in an Asset Catalog?

~~~yaml
# INTERNAL ASSET INVENTORY SCHEMA — illustrative example, not native scanner config.
asset:
  id: "checkout-api"
  team: "checkout"
  service_owner: "checkout-lead"
  security_contact: "appsec-owner"
  repo: "synthetic-checkout-repository"
  languages: ["java"]
  frameworks: ["spring-boot"]
  deployment_type: "containerized-api"
  business_criticality: "HIGH"
  exposure: "internet-facing"
  data_classification: "customer-data"
  security_surfaces:
    - "authN"
    - "object-authorization"
    - "payment"
  expected_sast_modules: ["api", "domain", "payment"]
  required_controls: ["semgrep-pr", "codeql-full", "staging-dast"]
  zap_roes_ref: "approved-staging-scope-id"
  policy_baseline: "security-baseline-v1"
~~~

Never store secrets or real user credentials in an asset catalog. A `zap_roes_ref` points to an owner-approved authorization record—it **does not grant scan permission by itself**.

### 3.2. Capability Matrix by Environment

| Capability | Java/Spring API | JS/SPA | Batch Worker | Notes |
| --- | --- | --- | --- | --- |
| Semgrep source rules | Usually valuable | Usually valuable | Language-dependent | Verify engine/mode |
| CodeQL extraction/queries | Build-specific | Build-specific | Support-dependent | Needs language/build DB |
| ZAP passive HTTP | When API reachable | When UI/HTTP reachable | Often N/A | Not a source scan |
| ZAP authenticated journeys | With ROE/test roles | With ROE/browser | Usually N/A | Scoped & auth-baselined |
| ZAP active | Only with separate ROE | Only with separate ROE | Usually N/A | Can cause side effects |
| Full CI quality contract | Required | Required | Required | Needs scope/provenance |

**Justified N/A** differs from **NOT_EVALUATED**. A batch job without an HTTP surface should never be forced to run ZAP just so all repos show the same number of tools.

### 3.3. Four Capability States

~~~text
SUPPORTED               → verified on current version/runner
CONDITIONALLY_SUPPORTED → requires specific add-ons/build/plan/config
NOT_SUPPORTED           → infeasible in that environment
NOT_TESTED              → lacks verification evidence
~~~

Never say "CodeQL Java is covered" after merely installing an extension without extracting a module; never say "ZAP API auth supported" before the runner passes a positive login baseline.

### 3.4. Selecting Minimal, Enhanced, and Specialized Profiles

| Profile | Standard Components | When Used |
| --- | --- | --- |
| **Minimal** | Baseline SAST, full periodic coverage, quality checks | New, low-risk, or small repos |
| **Enhanced** | Expanded rules, deep CodeQL queries, risk gates | Public APIs, sensitive business logic |
| **Specialized** | Custom sources/sinks, API auth tests, targeted DAST | Custom auth, gRPC, multi-tenant, high-impact |

Profiles **do not replace risk ownership**. If a repository needs specialized checks before capability exists, log a **gap record and mitigation plan** rather than letting it pass under a Minimal label.

## 4. Rule Catalog: Standard Metadata for Every Detection Control

### 4.1. Why a Rule ID Alone Is Not Enough

For multiple teams to share rules safely, every rule/query must document:

- **Stable, unique ID**, weakness taxonomy, and languages.
- Detection goal plus source/sink/guard assumptions.
- Applicable environments and known exclusions.
- Tool/mode/engine requirements.
- Default native severity vs. organizational priority mapping.
- Rule owner and reviewer/approval authority.
- Positive/negative regression fixtures.
- Expected false-positive contexts and limitations/known FNs.
- Last validated revision, changelog, and deprecation/rollback reference.
- Link to runbooks and evidence/triage questions.

### 4.2. Internal Catalog Entry

~~~yaml
# INTERNAL RULE CATALOG SCHEMA — not an executable Semgrep/CodeQL file.
rule:
  canonical_id: "ORG-JAVA-SQL-001"
  title: "Review dynamic SQL construction"
  category: "injection"
  taxonomy: ["CWE-89"]
  tool: "semgrep"
  original_rule_id: "org.java.dynamic-sql-review"
  source_revision: "ruleset-v1.4.0"
  languages: ["java"]
  applicable_components: ["server-application"]
  detection_goal: "locate suspicious SQL construction"
  assumptions:
    - "untrusted data must be verified by reviewer"
    - "some safe constant queries can match"
  severity_in_tool: "WARNING"
  priority_mapping_policy: "risk-policy-v2"
  supported_engines: ["tested-mode-placeholder"]
  fixtures:
    positive: ["SQL-VULN-01", "SQL-VULN-02"]
    negative: ["SQL-SAFE-01", "SQL-SAFE-02"]
  owner: "detection-engineering"
  reviewer: "appsec-rule-reviewer"
  runbook_id: "RB-SQL-TRIAGE"
  suppression_requires: ["reason", "approver", "scope", "expiry"]
  last_validated_in: "approved-test-run-id"
~~~

All IDs, modes, and revisions here are **examples**, not assertions that specific modes were tested.

### 4.3. Naming Conventions and Renaming Safety

A readable convention:

~~~text
ORG-<LANG>-<CATEGORY>-<NUMBER>
ORG-JAVA-SQL-001
ORG-JAVA-AUTHZ-002
ORG-JS-XSS-003
~~~

If an original rule ID changes, the normalizer needs a mapping/migration to avoid reporting fake "new vulnerabilities" or breaking ticket links. A **Canonical ID** can remain stable across native rule renames only when the semantic detection contract remains equivalent and reviewed.

### 4.4. A Rule Is Not a Release Policy

Rule `org.java.dynamic-sql-review` might emit `WARNING` to surface a candidate. Whether that candidate blocks release should not rely solely on native severity:

~~~text
Detector result:
  ruleId, source path, finding hypothesis, original severity

Review verdict:
  confirmed / reviewed FP / unknown

Policy decision:
  risk impact + exposure + SLA + exception + scope quality
  → ALLOW / BLOCK / REVIEW / INCOMPLETE
~~~

Changes to severity mapping must be versioned and reviewed independently—never hack rule logic to pass CI when the real issue is policy.

## 5. Versioning, Dependencies, and Configuration Precedence

### 5.1. Using Reproducible Versions

Any release needs **exact revisions** of:

- Scanner binary/engine/container digest.
- Semgrep rulepack and tool configuration.
- CodeQL CLI/action/query pack/source-sink models.
- ZAP core/add-ons/browser and automation plan.
- Normalizer/SARIF parser and risk policy.
- CI workflow templates.
- Source SHA/build artifact/deployment digest.

Branch names like `main` or mutable tags like `latest` are **insufficient** to replay a security decision. Pin approved immutable commits/digests/locks where supported and manage upgrades deliberately.

### 5.2. SemVer Is an Internal Policy, Not Proof of Compatibility

You can define `MAJOR.MINOR.PATCH` for rulepacks:

| Release | Example Policy | Impact to Measure |
| --- | --- | --- |
| Patch | Minor message/FP tweaks without altering intended critical coverage | Positive/negative regressions |
| Minor | New rules or expanded coverage | Newly detected TPs/FPs, resource load |
| Major | Behavioral changes, exclusions, severity/gate contracts | Full impact, migration, approvals |

This is an **internal convention**—never assume third-party packs obey SemVer or that a patch won't introduce false negatives. **Every new version still requires testing.**

### 5.3. Configuration Precedence Order

A clear hierarchy:

~~~text
1. Non-overridable safety and compliance constraints
2. Approved organization baseline
3. Approved service profile selected by asset taxonomy
4. Reviewed service-specific extensions
5. Time-limited scoped exceptions (with authority)
6. Runtime execution settings that cannot expand ROE
~~~

**Fail closed** on trust-boundary conflicts: a service repo must never disable a `required auth rule` or widen `ZAP target scope` via a lower-precedence override.

### 5.4. Banning Un-Governed "Wildcard Overrides"

Dangerous example:

~~~yaml
# Bad internal pseudo-config — DO NOT use.
exceptions:
  - path: "**/*"
    reason: "Too many alerts"
    expires: null
~~~

Valid exceptions require **rule ID, concrete source/scope, rationale, evidence, approver, expiry, and review triggers**; for DAST, they must also bind targets/roles/methods and ROE.

### 5.5. Upgrade Compatibility Matrix

| Change | Mandatory Check |
| --- | --- |
| Semgrep engine upgrade | Parse/taint semantics, rule tests, output schema |
| New Semgrep rulepack | Known TP retention, FP load, PR latency |
| CodeQL CLI/query pack upgrade | Database compatibility, build extraction, query completion |
| CodeQL source/sink model update | Positive/negative data-flow fixtures |
| ZAP image/add-on update | Automation jobs, browser/auth compatibility, safe stops |
| SARIF normalizer change | All relevant runs, fingerprints, no dropped results |
| Policy threshold change | Offline labeled gate decision replay |
| Reusable CI workflow change | Fork permissions, source SHA, artifacts, required jobs |

If an engine/query/database combination is incompatible, mark `NOT_COMPARABLE` and restore compatibility before making efficacy claims.

## 6. Lifecycle of a Shared Rule

### 6.1. Lifecycle States

~~~mermaid
flowchart TD
    A["PROPOSED: threat hypothesis"] --> B["DESIGNED: detection contract"]
    B --> C["TESTED: positive/negative fixtures"]
    C --> D{"Safety, false negatives and scan quality?"}
    D -->|Fail| B
    D -->|Pass| E["SHADOW: observe on real repositories"]
    E --> F{"Risk and operations guardrails?"}
    F -->|Fail| B
    F -->|Pass| G["APPROVED: pinned rulepack"]
    G --> H["MONITORED: FP/TP, coverage, cost"]
    H --> I{"Tune, deprecate or incident?"}
    I -->|Tune| B
    I -->|Retire| J["DEPRECATED with migration + rollback"]
    I -->|No| H
~~~

### 6.2. Required Fields in a Rule Change Request

~~~yaml
# Internal change-request contract.
change:
  id: "RULE-CHANGE-042"
  owner: "detection-engineering"
  rationale: "capture missing unsafe SQL data flow"
  affected_rule_ids: ["ORG-JAVA-SQL-001"]
  baseline_revision: "ruleset-v1.3"
  candidate_revision: "ruleset-v1.4"
  target_cohort: "java-payment-fixtures"
  source_and_engine_pins: ["synthetic-commit", "reviewed-engine"]
  required_tests:
    - "known critical TP retention"
    - "negative fixtures for prepared statements"
    - "rule load and parser success"
    - "scan coverage and p95 review budget"
  rollout: ["fixtures", "shadow", "limited", "general"]
  rollback: "approved-v1.3-reference"
  approval: "appsec-rule-owner"
~~~

### 6.3. Rule Definition of Done

A rule is not "ready to share" merely because its YAML syntax is valid. It requires a **threat explanation, fixtures, supported capabilities, false-positive limitations, owner, review/approval, docs, fail-mode tests, and release notes**.

### 6.4. Conditions Requiring Rollout Hold

- New rule model misses a confirmed high-impact TP.
- Required parser/engine lacks support for key syntax.
- Suppressions hide sensitive source areas.
- New false-positive flood exceeds review capacity with no mitigation.
- PR scan latency/CPU cost exceeds approved budgets.
- CI output schema shift causes the normalizer to drop findings.

Holding back a new rule **never means deleting newly discovered genuine findings**; keep the evidence and triage them.

## 7. Standardizing Severity, Priority, and Release Decisions

### 7.1. Native Severity Is Not Business Priority

| Axis | Meaning | Example |
| --- | --- | --- |
| Native severity | Semgrep/CodeQL/ZAP rule label | WARNING, ERROR, High |
| Technical confidence | Detector/reviewer evidence level | Candidate, confirmed |
| Asset criticality | Impact if compromised | Payment API vs. docs site |
| Exposure | Practical reachability | Public, partner, internal |
| Urgency/priority | What to tackle first | P0–P3 per policy |
| Release gate | Allow or halt build/release | ALLOW/BLOCK/REVIEW/INCOMPLETE |

A Semgrep `WARNING` inside shared authorization code can outrank an `ERROR` in a unit-test dummy fixture. **Never rewrite rule severity to hit release thresholds**; use versioned, evidence-backed policy mappings.

### 7.2. Technical Verdict vs. Workflow Disposition

~~~text
Technical verdict:
  CONFIRMED_TP / REVIEWED_FP / NEEDS_INVESTIGATION / NOT_EVALUATED

Workflow:
  NEW / IN_REVIEW / FIX_PENDING / FIXED_VERIFIED /
  RISK_ACCEPTED / SUPPRESSED_WITH_EVIDENCE / OVERDUE

Assessment quality:
  COMPLETE / PARTIAL / FAILED / SKIPPED / UNKNOWN
~~~

These live on three independent axes. A `CONFIRMED_TP` can sit in `RISK_ACCEPTED` with an expiry; it **never turns into an FP**. A `FAILED` assessment can still carry confirmed findings in the portion of source that scanned validly.

### 7.3. Controlled Policy Mapping

~~~yaml
# INTERNAL POLICY EXAMPLE, not Semgrep/CodeQL/ZAP CLI config.
policy:
  id: "org-security-policy-v2"
  classification:
    critical_assets: ["payment", "identity"]
    public_exposure_requires_review: true
  dispositions:
    confirmed_blocking_issue: "BLOCK"
    new_high_impact_unknown: "REVIEW_REQUIRED"
    reviewed_fp: "DO_NOT_BLOCK_EXACT_CASE"
    valid_risk_acceptance: "REVIEW_SCOPE_EXPIRY_AND_CONTROLS"
  assessment_quality:
    required_scan_failed: "BLOCK_OR_APPROVED_ASSESSMENT_WAIVER"
    required_module_missing: "INCOMPLETE"
    report_current_sha_mismatch: "INCOMPLETE"
  ownership:
    gate_policy: "security-governance"
    exception_authority: "designated-risk-approver"
~~~

A mature policy **includes policy tests** covering confirmed blockers, benign FPs, urgent unknowns, missing scans, expired waivers, and valid clean results.

### 7.4. Separating Severity Mapping Changes from Detector Changes

Suppose a policy raises all Medium auth findings to P1. A spike in P1 alert counts does not mean rules started finding new bugs. When plotting trends, preserve **original native severity** separately from **mapped policy priority**; attach rulepack and policy revisions to every observation.

### 7.5. Never Equate Gate Failure Directly with Tool Exit Codes

Exit code 0 can reflect valid zero findings—or an empty report from misconfigured scope. Nonzero exits can indicate policy findings, syntax mistakes, or network errors. Parse **result integrity, execution diagnostics, required scope, result payloads, and policy**, rather than relying on `if exit_code == 0 then pass`.

## 8. Shared Semgrep Rulepacks and Style Guides

### 8.1. Organizing Rule Repositories

Organize by:

- Languages/frameworks (`java`, `javascript`, etc.).
- Threat category (`injection`, `authz`, `secrets`, `misconfiguration`).
- Applicability (`api`, `worker`, `frontend`).
- Maturity (`experimental`, `reviewed`, `required`).
- Review owners, positives/negatives, and known limitations.

An experimental rule can run in shadow mode, but **must never become a required CI blocker** merely because its YAML sits in the central repo.

### 8.2. Illustrative Semgrep Rule Example

~~~yaml
# Illustrative rule, verify against your pinned Semgrep engine/version.
rules:
  - id: org.java.runtime-exec-review
    languages: [java]
    severity: WARNING
    message: >-
      Review OS process execution and whether command data is untrusted.
    metadata:
      category: security
      technology: ["java"]
      owner: detection-engineering
      reference: "RB-OS-COMMAND-REVIEW"
    pattern: Runtime.getRuntime().exec($CMD)
~~~

This rule is intentionally **heuristic**: it spots an API call warranting review, **not proof of command injection**. It may fire on commands fully controlled by the app. Never auto-label TP; proving taint flow requires appropriate engine-supported taint rules/models tested properly.

### 8.3. Rule Source Style Guide

| Attribute | Convention |
| --- | --- |
| Rule ID | Stable, unique, prefixed with org/language/category |
| Message | States hypothesis, risk, and review step; never asserts exploitability |
| Severity | Reflects rule semantics; not used alone to block all findings |
| Metadata | Owner, technology, reference/runbook |
| Language | Strictly tested languages only |
| Source/sink model | Documents untrusted source, sink, and sanitizer assumptions |
| Exclusions | Narrow, reviewed, avoiding skipping security-critical code |
| Fixtures | Positive, negative, edge cases, regressions |
| Documentation | Expected matches, limitations, FP patterns, remediation |

### 8.4. Test Fixtures and Reviewer Expectations

~~~java
class ExecFixture {
    void suspicious(String input) throws Exception {
        // ruleid: org.java.runtime-exec-review
        Runtime.getRuntime().exec(input);
    }

    void unrelated() {
        // ok: org.java.runtime-exec-review
        System.out.println("safe method with no process execution");
    }
}
~~~

This is a **rule matching test**, not full vulnerability ground truth: an `exec` call using a fixed allowlisted command still needs semantic review. Build separate negative/positive fixtures for **actual injection risk** when writing data-flow rules able to distinguish safe guards, keeping known vulnerable variants as guardrails.

### 8.5. Never Use Global Ignores to Suppress Alert Floods

~~~yaml
# BAD INTERNAL PSEUDOCONFIG — illustrates configuration to avoid.
ignore_paths:
  - "src/**"
  - "payment/**"
because: "too many alerts"
~~~

That strips critical modules from scanning. Where generated code genuinely lacks review value, document **generator source, expected paths, source maps/coverage impact, and code owner**, exempting it only after quality/risk-owner review. Excluded paths must still appear in the **coverage manifest with rationale**.

### 8.6. Three Outcomes of a Rule Review

1. **Approved required:** backed by tests, quality checks, maturity, and reviewed gate policies.
2. **Approved observe-only:** useful signal, though FP rate or latency isn't yet gate-ready.
3. **Rejected/deprecated:** unsuitable or regressive; needs migration while retaining historical evidence.

Every rule needs an **owner**—never leave experimental rules lingering indefinitely without accountability.

## 9. CodeQL: Standardizing Query Selection, Extraction, and Results

### 9.1. Query Packs Do Not Replace Build Contracts

CodeQL depends on a database built for the exact languages, build steps, and source revision. Even with the exact same query suite:

~~~text
Repo A: modules api + domain + payment extracted
Repo B: only api extracted because build failed
~~~

You cannot compare finding counts across those two repos as equal coverage. **CodeQL configuration baselines must pair with extraction diagnostics** and expected modules from the asset catalog.

### 9.2. Illustrative CodeQL Configuration

~~~yaml
# Illustrative GitHub CodeQL configuration style; verify actual
# action/CLI version, languages, query pack availability and path syntax.
name: "Reviewed Java security queries"
queries:
  - uses: security-extended
paths:
  - src/main
paths-ignore:
  - "**/generated/**"
~~~

This is a **CodeQL-style config example**, without claiming every repo has `src/main` or identical query suite/license/host support. Ignoring generated code requires **approved evidence**; `paths`/`paths-ignore` also behave differently depending on language and build workflow. Any unanalyzed required module must be recorded as an assessment gap.

### 9.3. Query Pack and Custom Model Governance

Custom CodeQL queries/models require:

- Supported languages and CodeQL database versions.
- Query ID, target vulnerability class, and severity rationale.
- Source/sink/sanitizer/guard definitions.
- Positive/negative code fixtures, including interprocedural variants.
- Compilation/query pack dependency pins.
- Query result stability and performance budgets.
- Reviewers/approvers, release notes, and rollbacks.

Specifically, **marking a function as a sanitizer** can introduce FNs if it fails to block every exploit path. Model edits must retain all known vulnerable positives.

### 9.4. Database and SARIF Quality

A valid CodeQL assessment verifies:

~~~text
source SHA current?
database created successfully?
expected languages/modules extracted?
required queries executed without critical errors?
SARIF schema and all relevant runs parsed?
report locations mapped to correct commit?
upload/host ingestion outcome tracked separately?
~~~

A SARIF containing `results: []` means only **no results inside that report**; it does not prove required modules or queries executed. An upload failure does not erase locally verified findings.

### 9.5. Normalizing Across CodeQL Revisions

Retain native query IDs, original severities, source paths, `codeFlows` if present, query pack versions, and semantic canonical IDs. When queries rename or lines shift, correlate with reviewer safeguards rather than spawning a brand-new vulnerability on every fingerprint shift. If a result vanishes after a query update, check against **same-source positive controls** before calling the code fixed.

### 9.6. Performance and CI Profiles

Fast PR feedback, periodic main full scans, and release deep queries are **separate obligations**. If full CodeQL takes too long, schedule it on main/release stages while enforcing **freshness requirements**—never claim a fast PR scan fulfills full CodeQL. Resource budgets, retention, and timeouts vary by codebase and runner; measure across **valid comparable runs**.

## 10. ZAP: Safe Profiles and Separating Testing Authorization

### 10.1. DAST Templates Need ROE Before Tool Flags

Never allow a "global ZAP default profile" to scan any arbitrary URL fed into it. Every service requires:

- Approved staging host(s), allowed paths/methods, and excluded routes.
- Environment and target build identity.
- Permitted passive, spider, browser, and active modes.
- Test auth users, roles, and owned fixtures.
- Request/time/rate budgets and stop/cleanup triggers.
- Authorized execution windows, owners, and contacts.
- Sensitive report redaction and retention rules.

**Active scans and authenticated journeys can mutate state or add load**, so run them only after formal approval. Never put production user credentials into shared templates.

### 10.2. Conceptual ZAP Automation Profile

~~~yaml
# INTERNAL ZAP PROFILE CONTRACT — not a directly runnable ZAP automation plan.
zap_profile:
  profile_id: "api-staging-passive-v1"
  target:
    environment: "isolated-staging"
    build_digest: "reviewed-deployment-digest"
    roe_id: "approved-ROE-042"
    host_alias: "api-staging.example.invalid"
    allowed_methods: ["GET", "HEAD"]
  mode:
    proxy_observation: true
    passive_rules: "approved-passive-profile"
    spider: "conditional-on-ROE"
    active_scan: false
  authentication:
    test_users: "references-to-owned-fixtures-only"
    positive_baseline_required: true
  safety:
    max_requests: 250
    stop_on_repeated_429: true
    stop_on_unexpected_5xx: true
    stop_on_out_of_scope_redirect: true
  output:
    redact_sensitive_headers: true
    store_in: "restricted-evidence-artifacts"
~~~

Figures and controls are **illustrative internal requirements**, not fields natively understood by the ZAP Automation Framework. Translate this profile into a tool-specific plan **after verifying add-ons/versions** and securing an actual ROE.

### 10.3. Passive ZAP Does Not Equal Full DAST

Passive rules analyze **observed traffic**. Seeing only the login page never proves protected APIs are clean. Without AJAX Spider or browser execution, an unreached SPA cannot be deemed safe. Quality contracts must compare **expected vs. actually reached routes/methods/roles**.

### 10.4. Positive Controls for Authenticated APIs

~~~text
Staging fixture A:
  GET /api/me -> identity A as expected
  GET /api/orders -> A-owned fixtures
Staging fixture B:
  GET /api/me -> identity B as expected
  GET /api/orders -> B-owned fixtures
Negative policy fixture:
  B cannot access object owned by A per app authorization rules
~~~

Never count a `200` HTML login page as reaching the API handler; a `403` from an edge WAF does not prove application AuthZ. A/B tests use strictly **synthetic owned objects** inside ROE.

### 10.5. DAST Stop and Cleanup Runbook

~~~text
If repeated 429 or sudden 5xx → stop and notify staging owner
If redirect leaves allowed host/path → do not follow
If auth session expired → protected scope not evaluated
If unexpected mutation occurs → stop and run approved cleanup
If request/time budget hit → partial safe stop, not success
If active job lacks ROE → do not launch it
~~~

A partial DAST run still yields valid observations, yet **does not satisfy full protected-scope obligations**. Never crank up rate limits just to make dashboards look pretty.

### 10.6. Stricter Governance for DAST Exceptions

A service lacking HTTP endpoints can be **documented N/A**; a service with APIs whose staging login fails is **NOT_EVALUATED**. Never use a "ZAP failed to run" exception to mask critical runtime coverage gaps. If testing must be deferred, record owner, expiry, compensating controls, and the formal security decision.

## 11. Building Reusable CI/CD Profiles Around Security Obligations

### 11.1. Four Non-Interchangeable Testing Triggers

| Event | Goal | Suitable Tools | Required Evidence |
| --- | --- | --- | --- |
| **PR/merge request** | Fast feedback on changed-code security regressions | Semgrep fast reviewed rules; CodeQL if setup/SLA fit | Exact PR SHA, ruleset, diff/full scope, current report |
| **Default branch** | Continuous baseline source protection | Full Semgrep, CodeQL required queries | Full planned modules/files, extraction, findings |
| **Release candidate** | Risk decision on exact releasing artifact | Latest valid SAST, exact source/build identity; targeted retests | Scan freshness, confirmed issues, waivers |
| **Approved staging deployment** | Runtime checks on exact app deployment | ZAP passive/authenticated/targeted tests per ROE | Target digest, user/role, handler/route coverage, stop state |
| **Periodic/scheduled** | Catch drift, deep checks, expired exceptions | Deep SAST, CodeQL query packs, approved DAST | Due obligations, last valid, owners, trends |

A fast PR scan **cannot replace** a full CodeQL database scan if policy requires it; a full static scan **cannot replace** authenticated DAST; a ZAP report **cannot verify** analyzed source code without source→build→deployment provenance.

### 11.2. Baselines Combine Required and Optional Controls

~~~yaml
# INTERNAL SCAN PROFILE, not native GitHub/GitLab/Jenkins config.
profile:
  id: "java-public-api-v1"
  applies_to:
    languages: ["java"]
    deployment: "http-api"
    exposure: "public"
  pr:
    required:
      - "semgrep-reviewed-fast"
      - "assessment-quality-gate"
    optional:
      - "codeql-on-pr-if-supported"
  main:
    required:
      - "semgrep-full"
      - "codeql-reviewed-security-suite"
  release:
    required:
      - "valid-and-fresh-full-sast-evidence"
      - "confirmed-risk-and-exception-review"
  staging:
    required_when_roe_approved:
      - "zap-passive-and-auth-baseline"
      - "approved-targeted-role-tests"
  evidence:
    require_source_sha: true
    require_rule_query_revision: true
    require_coverage_diagnostics: true
~~~

Required controls and schedules are **hypothetical templates**; calibrate to your threat model, application, and CI budget. `required_when_roe_approved` does not mean unapproved targets pass automatically: log **PENDING_APPROVAL/NOT_EVALUATED** and route to a risk decision.

### 11.3. Three Contracts in Every Runnable Profile

Every reusable template needs:

1. **Trigger contract** — PR/main/release/authorized staging, avoiding active DAST on untrusted PRs.
2. **Execution contract** — pinned tool images, validated inputs, tested capabilities, least-privilege tokens, resource limits, safe flags.
3. **Evidence/decision contract** — diagnostics, actual coverage, source revisions, normalized reports, and gates that fail closed on tool errors.

Without that third layer, organizations cannot tell whether a "green" scanner scanned completely or merely produced an empty report.

### 11.4. Trigger Isolation and Secrets

- Untrusted fork/PR code must never receive write tokens or production secrets just to scan code.
- Report uploads may need separate permissions from local analysis; track outcomes separately.
- Authenticated DAST credentials belong solely inside **approved staging security jobs** with scoping and auditing.
- Caches and artifacts cross trust boundaries; never restore untrusted executables/caches onto privileged runners.
- Reusable workflows must pin trusted revisions and protected policies—never let unreviewed PR edits override required gate configs.
- Enforce artifact retention limits and redact source snippets/tokens per policy.

**Never copy credentials or PATs into template configs.** Use vault or CI secret references scoped to authorized contexts.

## 12. Reference CI Pattern and Result Verification Contracts

### 12.1. Platform-Neutral Pseudopipeline

~~~yaml
# INTERNAL CI PSEUDOCONFIG — intentionally NOT any CI provider's syntax.
pipeline:
  id: "secure-source-scan-v1"
  triggers: ["pull-request", "main", "release"]
  permissions:
    repository: "read-only"
    report_upload: "scoped-to-trusted-job"
  jobs:
    - name: "input-attestation"
      validate: ["source_sha", "baseline_revision", "tool_digests"]
    - name: "semgrep-reviewed"
      require: ["required_rules_loaded", "planned_files_evaluated"]
      outputs: ["raw_json", "execution_diagnostics"]
    - name: "codeql-full-if-due"
      require: ["expected_modules_extracted", "queries_completed"]
      outputs: ["sarif", "query_diagnostics", "database_metadata"]
    - name: "normalize-security-evidence"
      require: ["schema_valid", "all_required_results_parsed"]
      outputs: ["canonical_cases", "provenance", "quality_status"]
    - name: "security-and-quality-gate"
      inputs: ["quality_status", "cases", "policy", "waivers"]
      decisions: ["ALLOW", "BLOCK", "REVIEW", "INCOMPLETE"]
  failures:
    missing_report: "INCOMPLETE"
    wrong_source_sha: "INCOMPLETE"
    scanner_timeout: "INCOMPLETE"
    required_tool_skipped: "INCOMPLETE"
~~~

Keywords `pipeline/jobs/require` express **internal logic** that must be translated accurately into GitHub Actions, GitLab CI, Jenkins, or your chosen platform and tested in trusted test pipelines.

### 12.2. Failure Modes to Distinguish

| Symptom | Scan Status | Handling |
| --- | --- | --- |
| Rules fully loaded, 0 matches in valid scope | COMPLETE, zero observed candidates | Clean **within scope**, not guaranteed zero risk |
| Semgrep rule download failed | FAILED | Quality gate does not pass |
| CodeQL extraction missed payments module | PARTIAL | Rebuild/re-run, record gap |
| CodeQL query timeout | PARTIAL/FAILED per obligation | Never call missing results safe |
| Invalid SARIF schema | Evidence invalid | Fix parser/report, preserve raw |
| Host upload 403, local scan valid | Analysis complete; delivery failed | Feedback quality obligation may fail |
| ZAP sees only login page | Protected scope NOT_EVALUATED | Fix auth fixture/ROE, not clean |
| Staging 429/5xx stop | PARTIAL_SAFE_STOP | Retain findings, log missing coverage |
| Required job skipped due to misconfigured CI rules | NOT_EVALUATED | Fix CI, mark obligation overdue |

Hosts may show zero alerts when ingestion fails; **empty UIs never replace execution records and raw artifacts**.

### 12.3. Two Independent Gates

The **Quality Gate** evaluates source SHA/build identity, tool/rule/query execution, coverage, and report integrity. The **Security/Risk Gate** evaluates verified/unknown cases, priorities, exceptions, and deadlines before releasing.

~~~mermaid
flowchart TD
    A["Required CI obligations"] --> B{"Tool execution and coverage valid?"}
    B -->|No| C["ASSESSMENT_QUALITY_GAP"]
    B -->|Yes| D["Normalized findings and triage evidence"]
    D --> E{"Confirmed blocking case?"}
    E -->|Yes| F["SECURITY_BLOCK / risk review"]
    E -->|No| G{"Urgent unresolved case or expired waiver?"}
    G -->|Yes| H["REVIEW_REQUIRED"]
    G -->|No| I["ALLOW for evaluated scope"]
    C --> J["Record all quality/security reasons"]
    F --> J
    H --> J
    I --> J
~~~

In real implementations, quality gaps **must not erase** observed confirmed issues. Reports can emit **multiple blocking reasons** simultaneously without short-circuiting and dropping data.

### 12.4. Testing Gates with Labeled Fixtures

~~~text
Case A: valid scan + zero blocking cases   → ALLOW in exact scope
Case B: confirmed critical open           → BLOCK
Case C: reviewed FP only                  → no security block for that case
Case D: required scanner skipped          → INCOMPLETE/BLOCK per approved policy
Case E: SARIF current SHA mismatch        → INCOMPLETE
Case F: urgent unknown in auth code       → REVIEW_REQUIRED
Case G: expired risk acceptance           → REVIEW/BLOCK
Case H: partial scan + confirmed TP       → report BOTH quality and security reasons
~~~

You do not need live production runs to test policy evaluators: use **synthetic normalized findings and fixture assessments**.

### 12.5. Evidence Freshness and Due Obligations

Yesterday's full CodeQL report may be invalid for today's release if source or critical modules shifted. Define:

- Last attempted vs. last **valid** assessment.
- Scan expiry/freshness windows by asset risk and event.
- Source SHA/branch/PR commit mappings.
- Rule/query/policy revisions.
- Required scope and tool modes.
- Exception expiries and pending review states.

Never update `last_valid_at` from a failed run or an empty report caused by missing modules.

### 12.6. Standardizing Exit Semantics by Tool and Version

There is no universal rule that "exit 0 means zero findings" across all scanners and modes. CLIs use exit codes for policy findings, config mistakes, network issues, or timeouts. Wrappers must **separate** exit status, process diagnostics, and result payloads per pinned version. When semantics are unclear, mark `INCOMPLETE` rather than guessing.

## 13. Shared Data Contract for Semgrep, CodeQL, and ZAP Outputs

### 13.1. Required Entities

~~~text
Asset: service/team/repository/criticality/exposure
Assessment obligation: required tool, due time, planned coverage
Assessment attempt: source/build/env, tool versions, execution
Raw observation: source location or HTTP request/response rule match
Canonical finding: semantic root cause and affected versions
Technical verdict: confirmed TP / reviewed FP / unknown
Workflow disposition: open / fixed verified / risk accepted / overdue
Release decision: allow / block / review / incomplete
~~~

Tracking only `findingCount` and `pipelineStatus` leaves you unable to answer **what was scanned, whether issues were real, who approved exceptions, or whether retesting is needed**.

### 13.2. Scanner-Neutral Assessment Schema

~~~yaml
# INTERNAL NORMALIZED ASSESSMENT SCHEMA, not a native SARIF/ZAP format.
assessment:
  id: "ASSES-ORG-001"
  service_id: "checkout-api"
  obligation: "main-full-sast"
  attempt_id: "CI-RUN-104"
  source:
    repository: "synthetic-repo"
    commit: "approved-sha"
    build_digest: "approved-build-digest"
  execution:
    tool: "codeql"
    cli_version: "pinned-reviewed-version"
    rule_or_query_revision: "org-pack-v1.4"
    profile_revision: "java-api-v1"
    policy_revision: "org-risk-policy-v2"
  coverage:
    expected_modules: ["api", "domain", "payment"]
    observed_modules: ["api", "domain", "payment"]
    required_queries_executed: true
    completeness: "COMPLETE"
  report:
    format: "SARIF"
    schema_integrity: "VALID"
    report_ref: "restricted-artifact-id"
    upload_state: "NOT_REQUIRED_FOR_THIS_FIXTURE"
  results:
    raw_observations: 27
    canonical_candidates: 19
    reviewed_tp: 3
    reviewed_fp: 4
    unknown: 12
  assessment_quality: "VALID_FOR_PLANNED_SCOPE"
~~~

Result counts must reconcile against canonical cases: `3+4+12=19`. Numbers are illustrative; an assessment may carry forward verdicts from an earlier revision only if **semantic conditions and current source remain valid**.

### 13.3. Findings Must Retain Original Tool Evidence

~~~yaml
# INTERNAL CANONICAL CASE SCHEMA.
finding:
  canonical_id: "CASE-SQL-042"
  service_id: "checkout-api"
  root_cause: "untrusted-input-to-sql-builder"
  observations:
    - {tool: "semgrep", rule_id: "org.java.dynamic-sql-review", run: "SG-101"}
    - {tool: "codeql", rule_id: "java/example-sql-query", run: "QL-102"}
  source_revision: "approved-sha"
  technical_verdict: "NEEDS_INVESTIGATION"
  risk_priority: "Q1"
  reviewer: "service-appsec-reviewer"
  due: "reviewed-date-placeholder"
  evidence_ref: "restricted/case-042"
~~~

Never auto-merge two SQL sinks just because they share a file or CWE; reviewers must confirm semantic source/sink/root-cause correlation. Equally, never spawn a "new vulnerability" when line numbers or fingerprints shift while the root cause stays identical.

### 13.4. Essential DAST Data Contract Fields

ZAP observations additionally require:

- Target environment, deployed artifact digest, and approved ROE reference.
- URL/route/method, test identity/role, and **handler reachability**.
- Passive/active job mode and ZAP core/add-on versions.
- Authentication positive controls (excluding raw credentials).
- Status of 302/login/WAF/429/errors and safe-stop reasons.
- Observed HTTP traffic coverage vs. planned operations.
- Security alert ID and redacted response evidence.

An edge WAF `403` does not prove application authorization. If the protected API wasn't reached, mark `NOT_EVALUATED`, never TN.

### 13.5. Keep Counting Units Distinct

| Metric | Correct Unit |
| --- | --- |
| Raw alerts | Tool observations per run/scope |
| Canonical findings | Verified semantic cases / root causes |
| TP/FP | Evidenced reviewed cases |
| Recall | TP/(TP+FN) **within a ground-truth benchmark** |
| Source coverage | Evaluated/planned files, modules, and query obligations |
| DAST coverage | Valid handler–route–method–role cases |
| Completion rate | Valid assessments / required due obligations |
| Fix success | Fixed verified / confirmed issues due for retest |
| PR gate correctness | Labeled true block/allow/review cases |

Never call `reviewed FP/(reviewed TP+FP)` the false-positive rate over the safe population; it is the share among reviewed alerts. **Unreviewed ≠ FP**, **not evaluated ≠ TN**.

### 13.6. Minimal Schema Validation Rules

~~~text
if report.source_sha != required.source_sha       -> INCOMPLETE
if required.ruleset_revision missing               -> INCOMPLETE
if required.modules not subset of actual.modules   -> INCOMPLETE
if scanner queries failed                          -> INCOMPLETE
if SARIF expected runs not parsed                  -> INCOMPLETE
if ZAP protected handler baseline failed           -> NOT_EVALUATED
if user-facing security verdict lacks evidence     -> NEEDS_REVIEW
if confirmed blocker and quality gap               -> preserve both reasons
~~~

A normalizer/parser error must never write `[]` and continue as clean. Fix/re-run invalid reports while preserving credible partial observations.

## 14. Shared Operational Runbooks: Structure and Quality Standards

### 14.1. Good Documentation Works at 2:00 AM

Runbooks cannot stop at "check logs" or "ask security." For real incidents, they must answer **trigger conditions, data to gather, allowed actions, stop/escalation points, decision owners, and closure criteria**. Docs must evolve alongside rule/config revisions with clear owners and review dates.

Minimum operational suite:

| Document | Audience | When Used |
| --- | --- | --- |
| **Getting started** | Repo/service owner | Onboarding a new repository |
| **Rule/query reference** | Developer, reviewer | Understanding why rules match and how to fix |
| **CI scan quality runbook** | Platform/on-call | Scanner errors, missing reports, timeouts |
| **Finding triage playbook** | AppSec, service owner | TP/FP/Unknown, dedup, source-to-sink |
| **DAST staging ROE procedure** | DAST operator, staging owner | Auth, safe stops, cleanup |
| **Release risk decision SOP** | Approver, release lead | Block/allow/review/waivers |
| **Rule change and rollback** | Detection engineer | Updating queries/ignores/normalizers |
| **Metric/report dictionary** | Security leadership | Interpreting trends accurately |

### 14.2. Standard Runbook Header

~~~yaml
# INTERNAL RUNBOOK HEADER CONTRACT, not executable config.
runbook:
  id: "RB-SCANNER-QUALITY-001"
  title: "Required scanner missing or incomplete"
  revision: "v1.2"
  trigger:
    - "required scan failed"
    - "source SHA mismatch"
    - "expected modules not evaluated"
  applies_to: ["semgrep", "codeql"]
  roles:
    initial_responder: "ci-platform"
    security_owner: "appsec"
    release_decision: "authorized-risk-approver"
  evidence:
    - "current CI attempt and source SHA"
    - "tool/rule/query version"
    - "execution diagnostics and coverage"
    - "raw report reference if any"
  safe_actions:
    - "stop false-success publication"
    - "retain credible partial findings"
    - "investigate and bounded rerun"
  prohibited:
    - "report failure as zero findings"
    - "disable security policy without approval"
  escalation: "security-oncall-if-critical-obligation"
  close_condition: "valid full required assessment or reviewed exception"
  review_cycle: "scheduled-owner-review"
~~~

Runbook bodies need **decision trees, version-verified commands, input/output examples, and cleanup steps**. Never store real access tokens in docs.

### 14.3. Every Procedure Needs "Stop Conditions"

Examples:

~~~text
Triage:
  STOP -> evidence/source identity invalid; fix assessment first.
ZAP:
  STOP -> out-of-scope redirect, repeated 429, unexpected 5xx.
Release:
  STOP/REVIEW -> confirmed blocker, unresolved urgent auth candidate.
Rule upgrade:
  HOLD -> previously detected critical TP lost on fixed fixture.
CI:
  FAIL -> required query set absent, report current SHA mismatch.
~~~

Without explicit stop conditions, operators keep pushing runs just to fill dashboard metrics even when validity breaks or staging suffers harm.

### 14.4. Repeatable "Triage a Finding" Pattern

~~~text
1. Confirm scanner assessment is valid in intended scope.
2. Confirm source SHA and rule/query revision.
3. Identify input/source, sink, sanitizer, reachable caller.
4. Consult business security invariant (principal/tenant/asset).
5. Decide minimal safe verification method.
6. Record CONFIRMED / REVIEWED_FP / NEEDS_INVESTIGATION.
7. Assign owner, due date, risk controls and fix location.
8. For confirmed bug, verify remediation on correct artifact.
9. Keep original evidence and audit disposition changes.
~~~

Do not require ZAP for every source finding. An SQL source flow can be verified via source review + isolated integration tests; a cookie/header issue needs passive HTTP responses; a BOLA candidate needs application authorization fixtures rather than WAF status codes.

### 14.5. "Scanner Failed Before Release" Pattern

~~~text
Trigger: required CodeQL Java full scan did not extract payment module.
Quality: INCOMPLETE, do not claim zero results.
Current evidence: preserve source findings from extracted modules.
Actions: inspect build mode, JDK, module inclusion and query diagnostics.
Retry: once dependencies are fixed; bounded retries, no endless loop.
Escalate: platform owner + security release approver.
Release: BLOCK/REVIEW or authorized assessment waiver per policy.
Close: validated scan of required modules with fresh source SHA.
~~~

When a scan fails alongside a confirmed vulnerability, preserve **both the quality and security reasons** without letting one cancel out the other.

### 14.6. "Safe Staging DAST" Pattern

~~~text
Preflight:
  approved ROE, exact host/path/method/roles, change window
  target artifact digest, test fixtures, rollback/cleanup
  positive auth baseline and owned synthetic data
Execution:
  passive checks / scripted limited role checks by approved plan
  request/time budget and real-time target health monitoring
Stop:
  repeated 429, unexpected 5xx, out-of-scope, session lost
After:
  cleanup, redact sensitive headers, compare planned/observed coverage
Decision:
  COMPLETE / PARTIAL_SAFE_STOP / NOT_EVALUATED and review required
~~~

All auth/role tests must use authorized principals and objects. Never switch to active scanning or production just because staging lacks data.

### 14.7. "Documentation as Code" Does Not Make Docs the Sole Authority

Docs belong in the same review flow as rulepacks, with versions, references, owners, changelogs, and broken-link checks. Yet merging a runbook **never grants DAST authorization**, **replaces risk approval**, or **proves runtime tools actually work**. Capabilities require live validation and approvals remain separate records.

## 15. Exception, Suppression, and Risk Acceptance Workflows

### 15.1. Four Distinct Decisions

| Situation | Right Approach | Wrong Approach |
| --- | --- | --- |
| Reviewed FP at exact source | Evidenced suppression or rule fix | Calling every alert from that rule an FP |
| Real TP fixed | Verified fixed on exact artifact | Alert vanished because rule was disabled |
| Real unpatched TP with approval | Time-bound, scoped risk acceptance | Marking technical verdict as FP |
| Scanner temporarily unable to run | Conditional assessment waiver with deadline | Treating empty reports as pass |

**Waivers** never turn technical candidates or security risks into "safe." They merely record an accountable decision within approved bounds.

### 15.2. Standard Exception Record

~~~yaml
# INTERNAL GOVERNANCE RECORD, not auto-consumed scanner config.
exception:
  id: "EXC-042"
  type: "SCOPE_LIMITED_FALSE_POSITIVE_SUPPRESSION"
  service_id: "checkout-api"
  canonical_case_id: "CASE-042"
  affected_rule_id: "org.java.dynamic-sql-review"
  source_scope: "src/main/java/example/ConstantQuery.java"
  justification: "reviewed trusted constant, no untrusted source"
  technical_verdict: "REVIEWED_FP"
  evidence_ref: "restricted/triage-review-042"
  requested_by: "checkout-owner"
  approved_by: "appsec-rule-reviewer"
  expires_at: "example-reviewed-expiry-date"
  recheck_on:
    - "source/path or guard changes"
    - "rule/model semantics change"
  audit_revision: "exception-revision-2"
~~~

Illustrative data. **Keep path and rule scopes narrow**; scoping to an entire sensitive folder or unclear root cause must trigger review/rejection. Never paste tokens or passwords into raw justifications.

### 15.3. When Exceptions Expire

~~~text
At expiry:
  1. Stop automatic renewal.
  2. Verify current source/artifact and rule revision.
  3. Determine still FP / confirmed risk / unknown.
  4. Require updated evidence and owner approval.
  5. If unapproved, policy decides REVIEW/BLOCK.
  6. Preserve history and effective dates.
~~~

Never count expired accepted risks as fixed; never leave suppressions active forever simply because "nobody reopened the ticket."

### 15.4. Proper Suppressions Must Be Verified with Negative and Positive Controls

If a rule generates FPs on prepared statements, add a negative fixture for safe bound queries while preserving the positive SQLi fixture. If tuning away FPs breaks detection of a critical positive case, **hold/roll back** rather than claiming higher precision just because raw alert counts dropped.

### 15.5. Separating Data Exceptions from CI Exceptions

Suppressions govern detector/alert interpretation; assessment waivers govern **missing required validation**. Approval authorities may differ. A service owner cannot drop in an ignore file to bypass a quality gate and label it an "approved risk acceptance." **Policy engines must separate** technical dispositions from execution obligations.

### 15.6. Exception Debt Dashboard

Track:

- Active exemptions by service, rule, and category.
- Expired/revoked exemptions.
- Exemptions missing approvers, evidence, or expiries.
- Critical confirmed risk acceptances.
- Suppression blast radius: files/rules/cases impacted.
- Events triggering re-review (source SHA, rule/model change, new incident).
- Waivers for missing scans and days since the last valid assessment.

"Zero new findings" in a service holding dozens of unreviewed suppressions is a **blind spot**, not maturity.

## 16. Code Review and Approval for Shared-Standard Changes

### 16.1. Change Classes and Approval Authorities

| Change | Mandatory Review |
| --- | --- |
| New Semgrep rule / taint tuning | Detection engineer + AppSec reviewer |
| New CodeQL query / source-sink model | Query maintainer + AppSec |
| Exclusions / ignore path edits | Code owner + security coverage owner |
| Severity / priority mapping edits | Security risk/governance approver |
| ZAP host/scope/mode edits | Staging owner + ROE approver |
| CI token permission edits | CI platform/security reviewer |
| Normalizer / SARIF parser edits | Tool owner + regression test owner |
| Waiver schema or validity edits | Governance/security approver |

This is a **reference delegation model**. One person can hold multiple roles in smaller orgs, yet high-risk changes require **independent review** and auditing—especially when rule changes affect release gates.

### 16.2. Change Request Template

~~~yaml
# INTERNAL change request.
change:
  id: "SEC-STANDARD-2026-042"
  title: "Add reviewed Java command-execution detection rule"
  requester: "detection-maintainer"
  baseline_profile: "java-public-api-v1.2"
  candidate_profile: "java-public-api-v1.3"
  affected_components:
    - "semgrep-rulepack"
    - "ci-review-budget"
  explicit_non_changes:
    - "no release threshold change"
    - "no ZAP ROE change"
  evidence:
    - "positive and negative fixture results"
    - "same-source comparison old vs new"
    - "PR p95 scan latency and FP review estimate"
    - "previously confirmed critical TP retention"
  rollout: ["test", "shadow", "canary", "general"]
  rollback: "approved-baseline-v1.2"
  approvals: ["appsec", "ci-platform"]
~~~

A config PR that simultaneously widens DAST scope, lowers CI thresholds, and adds Semgrep rules makes **attribution impossible**; separate change requests wherever feasible.

### 16.3. Definition of Done for a Policy-as-Code Change

- [ ] Clear *why* the change is needed (threat model or operational issue).
- [ ] Baseline/candidate revisions and affected services identified.
- [ ] Positive/negative regression tests included.
- [ ] Tests included for scanner failures and zero-result handling.
- [ ] Performance, cost, and reviewer-impact estimates documented.
- [ ] Security non-regression guardrails enforced.
- [ ] Explicit reviewer/approver and audit trail captured.
- [ ] Migration plan, docs, changelog, and rollback prepared.
- [ ] Post-rollout owner monitoring metrics and trial expiries.

A rule with valid YAML that causes timeouts across 30% of repos **fails the Definition of Done**.

### 16.4. Separating Rule Evaluation from Policy Evaluation

To improve detection with rule R2 while cutting false blocks with policy P2:

~~~text
Paired detector evaluation:
  R1 vs R2 on same source/engine/scope
  → TP/FP/FN, old confirmed TP retention, performance

Independent decision replay:
  P1 vs P2 on same labeled findings and valid scan states
  → false allow/block, review outcomes

Operational rollout:
  observe CI and triage workload by versioned profiles
~~~

Never treat rising green PR rates as proof a rule got smarter. A policy can "boost throughput" by letting confirmed blockers slip through; **false-allow guardrails** require dedicated testing.

### 16.5. Never Let Untrusted PRs Modify Required Baselines

CI workflows, rulesets, suppression lists, and policy configs are attack surfaces against the **measurement system itself**. Use protected references, reviewer independence, least-privilege checkouts, untrusted-fork isolation, and signed/immutable approved revisions where applicable. If a PR can turn off required scanners and self-pass, the entire dashboard loses credibility.

## 17. Incident Runbook: Fixing Scanners Without Creating Fake "0 Findings"

### 17.1. Classifying Failure Layers

| Layer | Symptom | Action |
| --- | --- | --- |
| Invocation | CI job skipped, permissions, runner | Quality gap; check triggers/trust boundaries |
| Acquisition | Rulepack/query dependencies fail to fetch | Check pinned sources, network, and locks |
| Extraction | CodeQL misses Java module | Inspect build/database; never mark clean |
| Analysis | Syntax/parser/query timeouts | Review engine and rule/query support |
| Runtime | ZAP auth expired, WAF, 429/5xx | Stop per ROE; protected scope NOT_EVALUATED |
| Output | Broken SARIF/JSON or missing runs | Preserve raw, fix parser |
| Ingestion | Host upload rejected | Retain local TPs, fix report delivery |
| Policy | Gate passes missing reports | False-allow regression; review gate |
| Governance | Expired waiver, broad ignore rule | Escalate to approver; revert if needed |

Separating layers clarifies ownership and avoids pointless retries. A **SARIF upload** failure does not erase locally confirmed TPs; a **CodeQL extraction failure** breaks coverage even if upload succeeds.

### 17.2. Standard Recovery Sequence

~~~text
1. Record affected service(s), source SHA, versions, obligations.
2. Preserve raw reports and diagnostics with restricted access.
3. Classify invocation/acquisition/build/analysis/output/ingestion failure.
4. Preserve credible partial findings and any confirmed critical case.
5. Mark required obligations INCOMPLETE if source/scope not valid.
6. Stop any unsafe ZAP job and notify staging owner.
7. Assign owner, root cause and bounded retry plan.
8. Escalate release decision to authorized risk approver.
9. Rerun on approved source/target after fixing root cause.
10. Validate required coverage, current source and report integrity.
~~~

Never "quick-fix" with `continue-on-error` and emit an empty `[]` report to turn CI green. An assessment waiver may exist under policy, recording **owner, reason, expiry, compensating controls, and risk decision**—never faking a scanner pass.

### 17.3. Recovery Acceptance Criteria

- Right scanner engine/ruleset/query versions loaded.
- Expected source/build/deployment identity verified.
- Required modules/files/route-role cases genuinely evaluated.
- No unreported critical parser/query/auth errors.
- Raw artifacts intact and current-run identifiers match.
- Report parsed into normalized cases without dropping results.
- CI feedback and security gates restored.
- Previously confirmed findings still tracked.
- Any remaining gaps explicitly owned and overdue-aware.

A valid targeted test **does not satisfy** full periodic obligations. On partial recovery, record `PARTIAL` and continue under SLA.

### 17.4. Postmortems Update Shared Standards

Any multi-repo incident should ask **why the blast radius was wide**, which fixtures were missing, whether canaries were representative, why validators missed the gap, whether runbooks were clear, and which failure-mode tests templates need. Aim to strengthen **guardrails, provenance, and instructions**, rather than telling people to "be more careful."

## 18. Phased Rollout and Rollback

### 18.1. Four Deployment Lanes

~~~mermaid
flowchart LR
    A["Proposal and threat rationale"] --> B["Fixtures + schema/failure tests"]
    B --> C["Same-source paired replay / A-A stability"]
    C --> D["Shadow on selected repos"]
    D --> E{"TP retention, quality, cost guardrails"}
    E -->|Fail| F["Hold, tune, rollback"]
    E -->|Pass| G["Canary approved services"]
    G --> H["Waves across compatible profiles"]
    H --> I["Metrics, exceptions and audit"]
    I --> J{"Regression?"}
    J -->|Yes| F
    J -->|No| I
~~~

### 18.2. Shadow Does Not Replace Required Gates

In shadow mode, vetted R1 and policy P1 still govern merges/releases while candidate R2 runs **on the exact same SHA** and writes separate artifacts. Analyze new/lost TPs, introduced FPs, tool validity, p95 latency, and reviewer load. A genuine TP caught by R2 still needs triage even in observe-only mode.

### 18.3. Picking Representative Canaries

Intentionally select diverse languages/build modes, small/large repos, critical APIs, frontends, CI runners, and a ROE-backed DAST profile if applicable. Never pick only tiny low-alert repos—you'll miss CodeQL extraction regressions in Java monorepos or ZAP auth failures on protected APIs.

### 18.4. Guardrails Before General Rollout

| Condition | Pass When | If Failed |
| --- | --- | --- |
| Previously confirmed critical TPs | None lost | Hold/revert |
| Tool/rule/query execution | Required parts complete | Quality fail |
| Source/route coverage | Matches expected scope | Fix/rerun |
| Reviewed FP burden | Within approved budget | Tune/shadow |
| p95 feedback/CPU | Within SLO/capacity | Optimize/schedule |
| CI gate false allow | Blocks must-block fixtures | Reject policy |
| ZAP ROE/safety | Never exceeds approved scope | Stop/incident |
| Report parser | All intended results retained | Roll back converter |
| Recovery | Old revision restorable | Do not scale yet |

These thresholds are **org-defined upfront**, not mandatory standards from Semgrep, OWASP, or NIST.

### 18.5. Migration When Rules Rename or Deprecate

~~~text
old native rule ID -> reviewed new rule mapping if semantically equivalent
old findings fingerprints -> canonical case lineage
old suppressions -> reevaluate against new detection semantics
old policy revision -> replay labeled decisions
old runbook reference -> updated supported successor
repository version pins -> staged update wave
~~~

Never auto-transfer suppressions when source/sink models change. **Rolling back a detector never deletes newly detected genuine findings**; preserve evidence and remediation cases.

### 18.6. Avoid "All or Nothing" Rollouts

If a new Semgrep rule breaks parsing, roll back just the rulepack to restore the baseline while keeping confirmed issues; if a ZAP plan violates ROE, halt DAST immediately while independent SAST keeps running. Release playbooks must map blast radii and profile dependencies.

### 18.7. Update Documentation Alongside Each Wave

Each wave delivers baseline/candidate refs, migration notes, service-owner onboarding checklists, new FP caveats, support contacts, rollout dates, stop criteria, and rollback plans. Updating rulepacks without updating runbooks causes teams on the same scanner to handle alerts differently.

## 19. RACI and Decision Rights Across Multiple Teams

### 19.1. Roles

- **Security program:** baseline controls, governance, risk-owner coordination.
- **Detection engineering:** Semgrep/CodeQL rules, fixtures, query packs, FP tuning.
- **CI/platform:** runners, reusable workflows, permissions, artifacts, cache integrity.
- **DAST/staging:** target ROE, ZAP plans, auth fixtures, safe stops/cleanup.
- **Service owner:** business invariants, remediation, regression evidence.
- **AppSec reviewer:** TP/FP/Unknown technical verdicts, critical case reviews.
- **Risk approver:** time-limited exceptions and release decisions.
- **Program analytics:** trustworthy metrics, coverage, and drift reporting.

One person may wear multiple hats in small companies, yet **high-risk decisions require clear accountability and independent review**.

### 19.2. Illustrative RACI

| Activity | Security | Detection | Platform | Service | Risk Approver |
| --- | --- | --- | --- | --- | --- |
| Baseline requirements | A | C | C | C | I |
| Semgrep/CodeQL rules | C | A/R | C | C | I |
| Reusable CI workflow | C | C | A/R | C | I |
| ZAP scope/ROE approval | C | I | C | R | A* |
| Technical triage verdict | A/R | C | I | R/C | I |
| Source remediation | C | C | I | A/R | I |
| Risk acceptance | C | I | C | C | A/R |
| Scanner restoration | C | R | A/R | C | I |
| Metrics and drift review | A | R/C | R/C | C | I |

`A` Accountable, `R` Responsible, `C` Consulted, `I` Informed. `A*` for ZAP ROE is a role placeholder; **in reality testing permission belongs strictly to the asset/staging authority**, never granted automatically just by holding a security title.

### 19.3. Adoption Contract for a Repository

~~~yaml
# INTERNAL SERVICE ADOPTION RECORD.
adoption:
  service_id: "checkout-api"
  owner: "checkout-team"
  profile_id: "java-public-api-v1"
  profile_revision: "approved-immutable-commit"
  risk_policy_revision: "org-policy-v2"
  capabilities:
    semgrep: "SUPPORTED"
    codeql_java_build: "SUPPORTED"
    zap_staging: "CONDITIONALLY_SUPPORTED"
  controlled_deviations:
    - {id: "DEV-042", reason: "special code generator", owner: "build-team"}
  obligations:
    pr: ["fast-reviewed-sast", "quality-gate"]
    main: ["full-semgrep", "full-codeql"]
    staging: ["approved-roe-dast-when-due"]
  support_runbook: "RB-ONBOARD-JAVA"
~~~

Adoption is never just copying a YAML file. Verify the **first valid assessment, exact source scope, permissions, owner, profile revision, and exception state**.

### 19.4. Empowering Service Teams Appropriately

Security/detection teams manage rules/models and complex cases; service owners own fixes and domain tests; automation normalizes/routes candidates without inventing un-evidenced FPs; risk approvers sign exceptions. Dumping every issue onto two AppSec reviewers who cannot edit source yields "100% scanners installed" alongside an ever-growing verification backlog.

### 19.5. Training and FAQs Are Core Deliverables

Developers must know:
1. Why rules match and where supporting evidence sits.
2. How to fix safely and add regressions.
3. When to request FP reviews or exceptions.
4. What to do when CodeQL extraction or report uploads fail.
5. When to involve AppSec specialists or staging owners.
6. How to inspect current profile revisions and changelogs.
7. What to do if ZAP hits 429s or expired auth.
8. Who approves releases when a required control is down.

Documentation succeeds when teams resolve these scenarios **without relying on one person's memory**.

## 20. Operational Capacity and Scaling Costs

### 20.1. Shared Workflows Still Consume Real Resources

Full CodeQL Java scans use far more CPU/RAM than fast Semgrep, while authenticated ZAP jobs consume staging capacity and risk side effects. Across many repos, budget for:

- Eligible service count and scan obligations.
- PR, main, release, staging, and periodic triggers.
- Tool/mode runtimes and costs measured on valid runs.
- Runner concurrency, memory, and cache provenance.
- Developer feedback SLOs.
- Reviewer/triage bandwidth.
- Staging request/time budgets.
- Urgent incident override priority.

Never schedule every weekly full/deep scan at the exact same minute and dismiss runner-exhaustion failures as "low-priority noise."

### 20.2. Simple Capacity Math

Suppose 35 repositories each owe one weekly full SAST run:

~~~text
20 Java repos × 24 runner-min = 480 runner-min
10 JS repos   × 12 runner-min = 120 runner-min
 5 small repos × 6 runner-min =  30 runner-min
Total                         = 630 runner-min/week
~~~

If budget is **500 runner-min/week**, you face a **130 runner-min** deficit before retries. Increase capacity or adjust distribution/cadence under approved policy; **never silently skip required scans**.

### 20.3. "Scanner Finished" Is Not Enough

If a new rulepack emits 300 candidates/week while reviewers clear 40 canonical cases/week, backlogs pile up. Invest in:

- Reviewer calibration and service-owner participation.
- FP tuning backed by positive/negative fixtures.
- Semantic dedup and owner routing.
- Q0/Q1 fast lanes, due dates, and aging.
- Sampling Q2/Q3 to gauge rule quality without auto-dismissing unreviewed items.
- Verified fixes rather than ticket closures.
- Adequate time to validate real impact on security-sensitive paths.

### 20.4. When to Run What?

~~~text
On PR: quick reviewed checks, exact source SHA.
On main: full Semgrep/CodeQL controls, verify extraction/coverage.
On release: evaluate freshness, confirmed blockers, exceptions.
On approved staging: safe passive/targeted ZAP with ROE.
On periodic cadence: deep checks, overdue scans and exception expiry.
On event: auth/tenant change, exploited advisory, incident, critical migration.
~~~

A DAST obligation lacking an approved ROE must stay governed as **PENDING_APPROVAL/NOT_EVALUATED** with an owner rather than drifting into production. A quick PR scan **never replaces** full periodic source assessments.

### 20.5. Optimizing Speed Safely

Cache integrity-verified tool binaries/container layers, parallelize independent jobs within budgets, separate quick vs. deep profiles, reuse normalized canonical findings, and batch by rule family. However, **better PR p95 achieved by skipping required rules** is not optimization; always measure coverage and quality alongside latency.

## 21. Metrics and Scorecards for Shared Standards

### 21.1. Separating Adoption, Reliability, Detector Quality, and Actual Risk

| Axis | KPI | Denominator / Conditions |
| --- | --- | --- |
| Adoption | Repos on approved baseline | Eligible planned repos |
| Reliability | Valid scans completed | Required obligations due |
| Coverage | Actual source/modules evaluated | Required source/modules |
| Runtime | Valid route/method/role handler cases | Planned authorized cases |
| Detector quality | TP/FP on reviewed sample | Reviewer evidence & sampling |
| Rule regression | Previously detected critical TPs lost | Same-source known positives |
| CI quality | False allow/block policy cases | Labeled decisions |
| Developer experience | PR p50/p95, cost | Comparable valid assessments |
| Verification process | Time to verdict | Canonical prioritized cases |
| Actual remediation | Fixed and verified cases | Confirmed issues due for retest |
| Governance | Expired/unreviewed exceptions | All active/expired records |

### 21.2. Numerical Example

~~~text
Eligible repositories: 35
Adopted approved profile: 28
Adoption rate = 28/35 = 80%

Required full assessments due: 35
Completed valid: 30
Valid completion rate = 30/35 ≈ 85.7%
Missing/incomplete obligations = 5
~~~

**80% adoption does not mean 80% of code is secure.** **85.7% full-scan completion does not mean 85.7% of services have zero vulnerabilities.** Always tie both to asset/source/rule versions, quality, and triage outcomes.

### 21.3. Rule-Change Dashboard

Every version switch should display:

- Change ID and effective timestamp.
- Same-source/cohort comparator.
- New/retained/lost confirmed TPs.
- Reviewed FPs introduced/resolved.
- Source and query execution coverage.
- PR latency/runner cost.
- Unknown backlog shifts.
- Rule/model/normalizer revisions.
- Explicit quality gaps.

If alerts drop because the `payments` module missed extraction, charts must highlight a **coverage failure**, not claim higher precision.

### 21.4. Runbook Quality Is Measurable Too

- Median time from onboarding to first valid scan.
- Restore time for required scanner failures.
- % incidents with usable runbooks and exact owners.
- % policy changes backed by paired replay/failure tests/rollbacks.
- % exceptions with full approvers/expiries/evidence.
- Count of repeat questions missing from docs.
- Time since last compatibility matrix/owner review.
- Count of rollouts held due to TP/quality regressions.

A 100-page wiki full of broken CLI flags that nobody reads **does not prove maturity**.

### 21.5. Always Preserve Insufficient-Evidence Statuses

~~~text
NOT_EVALUATED  -> no valid assessment for a required item
INCOMPLETE     -> assessment ran yet lacked scope/query/report quality
UNKNOWN_RISK   -> finding lacks a technical reviewer verdict
~~~

Never overwrite these with 0 or CLEAN. One service can **simultaneously hold a CONFIRMED_TP and an INCOMPLETE full scan**.

### 21.6. Risk-Driven Review Cadence

| Cadence | What to Review |
| --- | --- |
| Daily/PR | Tool validity, critical new findings, required checks |
| Weekly | FP patterns, triage backlog, overdue obligations |
| Monthly | Adoption/version drift, waivers, scan capacity |
| Quarterly | Threat model changes, rulepack maturity, runbook audits |
| Post-incident | Event-specific controls, missed detections, and fixes |

Do not treat weekly/monthly/quarterly cadences as rigid universal SLAs. Match them to risk, change velocity, contractual/regulatory obligations, and real human capacity.

## 22. 0–30–60–90-Day Multi-Team Rollout Roadmap

Milestones are **planning examples**, not hard commitments or legal requirements. Small organizations move faster; heavily regulated systems require longer review cycles. What matters is each stage's **acceptance criteria**.

### 22.1. Days 0–30: Establishing a Measurable Baseline

**Goal:** gain clear visibility into asset owners, running tools, configuration drift, and minimum supported standards.

1. Inventory repositories, languages, critical assets, and deployment models.
2. Select initial reviewed Semgrep rulesets and CodeQL query baselines for supported languages/builds.
3. Write source→build→deployment and scan-quality data contracts.
4. Stand up the rule catalog with IDs, owners, fixtures, runbooks, and review policies.
5. Build a CI quality validator and offline policy decision fixtures.
6. Define the ZAP ROE approval workflow; hold active testing until authorized.
7. Pilot 2–3 representative repositories with baseline metrics.

**Exit criteria:** at least one valid source baseline assessment per pilot, actual coverage, positive/negative rule tests, clear ownership, outage runbooks, and rollback capability. **Never declare success merely because the installer exited 0.**

### 22.2. Days 31–60: Controlled Expansion

**Goal:** roll out reusable profiles across multiple repos without creating blind spots.

1. Shadow-test rulepack upgrades on same-source fixtures.
2. Canary repositories varying in size, language, and exposure.
3. Verify CodeQL extraction on key modules; validate SARIF across all relevant runs.
4. Roll out reusable CI templates with protected policies and least-privilege permissions.
5. Train service owners on TP/FP/Unknown triage and fix verification.
6. Standardize exception schemas, waiver approvals, and expiry checks.
7. Start approved staging passive/targeted ZAP profiles under ROE.
8. Measure required scan completion, PR p95, FP review burden, and critical TP retention.

**Exit criteria:** canaries pass quality/security non-regression with zero hidden missing-scope passes; owners handle failures competently; rollbacks are rehearsed.

### 22.3. Days 61–90: Sustainable Operations

**Goal:** eliminate manual drift and sustain high-quality evidence.

1. Expand in waves/tiers to capability-ready repositories.
2. Enable monitoring for overdue/last-valid assessments and config drift.
3. Automate routing of canonical findings to service owners.
4. Track Q0/Q1 triage, unknown age, and verified fixes.
5. Measure rule/query upgrade impact via paired fixtures and sampled triage.
6. Run rollback drills and runbook tabletop exercises.
7. Audit high-impact exceptions, expiries, and policy gate failure tests.
8. Summarize remaining gaps and plans for specialized controls.

**Exit criteria:** in-scope repos carry pinned owners/profiles, required obligations are accurately measured, critical unknowns/waivers are governed, scanner outages never fake PASS, and runbooks work under operational pressure.

### 22.4. States That Cannot Be Called "Onboarded"

- Copied YAML exists, yet Semgrep loads zero rules.
- CodeQL Action exists, yet the database misses required Java modules.
- ZAP report exists, yet auth fixtures hit only the login page.
- Pipeline shows GREEN because optional checks skipped.
- Suppressions lack owners or expiries.
- Rulepack revisions are unreproducible.
- Finding registry marks unknowns as false positives.
- Nobody knows how to roll back a broken scanner upgrade.

**Onboarding is complete** strictly within approved scope backed by execution/coverage evidence, sound gates, and documented ownership; gaps must stay visible separately.

## 23. Case Study: 35 Repositories, Three Tools, and One Shared Standard

### 23.1. Simulated Context

A hypothetical enterprise operates:

- **20 Java/Spring APIs**, several using custom authorization interceptors.
- **10 JavaScript/TypeScript apps**, including SPAs and HTTP APIs.
- **5 small service/batch repositories**, some with no HTTP surface.
- Semgrep runs in some repos; CodeQL runs on select Java projects; ZAP runs manually on staging.
- Multiple tool versions and ignores diverge widely; no shared runbook exists.
- A small AppSec team triages hundreds of findings.
- The release lead wants **standard templates, not 35 manual snowflake setups**.

All numbers are **training scenarios**, not benchmarks or audits of a real company.

### 23.2. Baseline: Uncovered Gaps

| Hypothetical Metric | Baseline |
| --- | ---: |
| Eligible repositories | 35 |
| Repos using approved shared template revision | 0 |
| Repos with any local SAST | 26 |
| Repos with reliable full planned-source evidence | 18 |
| Repos with approved staging DAST ROE | 5 |
| Repos with waivers lacking expiry | 7 |
| Repos with clear scanner failure runbooks | 3 |
| Required full-scan obligations with validity diagnostics | Inconsistent |

The 7 repos lacking SAST are not automatically "clean"; repos running local SAST might not cover full source/queries. Step one is **inventorying and classifying gaps**, not blindly throwing ZAP at every service.

### 23.3. Defining Three Profiles

~~~text
P-JAVA-API:
  full Semgrep Java reviewed rules
  CodeQL reviewed Java security query suite
  role-based staging ZAP when approved
  risk policy for auth/payment/tenant changes

P-JS-WEB:
  reviewed Semgrep JavaScript rules
  CodeQL JS/TS profile where capability tested
  approved web/browser/passive ZAP scope
  UI/API authentication runbook

P-BATCH:
  applicable SAST/query checks
  no ZAP HTTP obligation if no HTTP surface
  config/secret scanning and software supply-chain controls
  explicit N/A rationale for DAST
~~~

A batch worker marked `N/A` for ZAP **differs** from a public API marked `NOT_EVALUATED` due to broken staging login. Templates must distinguish both states.

### 23.4. Piloting Three Repositories

- **Checkout API:** Java, public, payments; needs complete CodeQL extraction across modules plus SQL/auth rules.
- **Customer SPA:** TypeScript; must validate browser/route coverage and protected API contexts.
- **Nightly worker:** no public HTTP surface; ZAP profile marked N/A with owner/rationale.

The pilot must test both **successful scans** and **deliberate failure injections**:

~~~text
Semgrep ruleset missing -> quality INCOMPLETE
CodeQL payments module missing -> quality INCOMPLETE
ZAP login HTML 200 -> protected routes NOT_EVALUATED
SARIF parser ignores second run -> parser validation fail
Untrusted PR tries to alter security policy -> independent gate remains
Confirmed critical TP retained in rule R2 -> required rollout criterion
~~~

### 23.5. Broad Suppression Proposed for a Noisy Rule

One repo emits 120 Java alerts on `Runtime.getRuntime().exec`; a developer suggests suppressing all of `src/main/java/**`. A detection engineer checks and finds 100 alerts are trusted test/demo utilities, while 20 involve process launching fed by job config inputs.

**Right decision:** reject global ignores. Build negative fixtures for trusted fixed commands and positive fixtures for untrusted input→command, apply scoped reviewed FP exceptions, and tune the rule on the **same source benchmark**. Genuine cases get owners; if a critical TP disappears under the new rule, hold rollout even if total alerts fell.

### 23.6. CodeQL Module Coverage Must Be Proven

A Java repo reports 0 CodeQL high findings post-upgrade. Yet extraction manifests reveal `payments` was omitted because the build command skipped compiling that module.

**Decision:** report `INCOMPLETE` and fix extraction. Never credit the query pack or mark the code fixed. Meanwhile, keep any local findings visible and enforce release quality gates per policy.

### 23.7. Staging ZAP Hits Authentication Drift

Customer SPA public baseline sees only the landing page. After the auth setup script shifts, the scanner gets `200` login HTML instead of protected API JSON.

**Decision:** mark protected API `NOT_EVALUATED`. Stop publishing false coverage metrics, check test principal `/api/me` and handler/fixture baselines, and retest strictly under approved ROE. Never point active scans at production just to find more routes.

### 23.8. Runner Capacity Needs Realistic Budgeting

Weekly full scans across all 35 repos estimate:

~~~text
20 Java × 24 runner-min = 480
10 JS   × 12 runner-min = 120
5 small ×  6 runner-min =  30
Total = 630 runner-min per week
Budget = 500
Deficit = 130 runner-min before retries
~~~

Resolution: raise approved runner budgets or stagger schedules subject to criticality/freshness limits. Never call silently skipping required scans "optimization."

### 23.9. After One Hypothetical Rollout Wave

| Metric | Simulated Value | Accurate Interpretation |
| --- | ---: | --- |
| Approved template adopted | 28/35 = 80% | Adoption, not yet security assurance |
| Valid full SAST obligations | 30/35 ≈ 85.7% | 5 required gaps remain visible |
| Rulepack source coverage failures | 2 | Tool/platform owner resolves |
| ZAP protected auth baselines failed | 1 | Protected DAST incomplete |
| Waivers missing expiry post-governance | 0 | Does not mean accepted risks are fixed |
| Canonical cases triaged | 18 TP, 42 FP, 450 Unknown | 510 cases in evaluated cohort |
| Critical TPs lost in candidate rule | 1 | Candidate rollout **HOLD** |
| Source fixes verified | 9 | Remediations backed by regressions |

The table illustrates **28 repos on the shared profile** while a couple of migrating repos still pass quality contracts via local full scans, yielding 30 valid full obligations. Always specify cohorts and methods rather than blending two distinct ratios. The three failure counts represent **different issue types**—never add them into three vulnerabilities.

### 23.10. When a Security Owner Pushes Rule R2 Everywhere

Candidate rule R2 improves verified TP detection on select fixtures yet **misses one confirmed critical TP** in checkout. Non-regression fails. The team:

1. Keeps R1 required without altering production CI baselines.
2. Runs R2 in shadow mode with separate evidence.
3. Triages newly detected genuine cases.
4. Fixes the model and adds a positive fixture for the missed critical path.
5. Replays R1/R2 on the same source, measuring FP load and p95.
6. Approves only once guardrails pass and owners sign off.

A strong program can **hold back an unfinished improvement** while preserving genuine gains uncovered during the trial.

### 23.11. Case Study Takeaways

- Governing baselines differs from installing scanners.
- CI must distinguish **valid assessments from empty/failed outputs**.
- Rule catalogs with lifecycles/tests prevent dangerous suppressions.
- CodeQL source coverage and ZAP authenticated reachability need separate evidence.
- Asset-tailored profiles beat one forced configuration across all repos.
- Canaries, version pins, and rollbacks contain blast radius.
- Reports must separate **confirmed TPs, reviewed FPs, Unknowns, not evaluated, and accepted risks**.
- Adoption metrics track program rollout, never proving source-wide safety alone.

## 24. 12-Step Runbook to Standardize Rules, Configs, and Operational Docs

### Step 1 — Confirm Scope and Owners

List eligible repos/services, criticality, languages/builds, deployment surfaces, service owners, and security authorities. Never scan third parties or production merely for template uniformity.

### Step 2 — Inventory Actual State

Record tool/engine revisions, current scanner modes, ignores, CI permissions, actual source/route coverage, and existing waivers. Classify **SUPPORTED, CONDITIONAL, NOT_TESTED, NOT_SUPPORTED** per environment.

### Step 3 — Define Baseline and Specialized Profiles

Pick minimum reviewed controls, source/security obligations, and criteria for switching to specialized profiles. Separate N/A from NOT_EVALUATED. Require approvers for policy overrides.

### Step 4 — Build the Rule/Query Catalog

Assign stable IDs, categories, languages, source/sink assumptions, owners, severity rationale, limitations, fixtures, changelogs, docs/runbooks, and fallbacks.

### Step 5 — Write Positive/Negative Tests

Every rule/model needs known vulnerable and safe controls, old critical TP regressions, realistic frameworks/guards, and holdouts where needed. Verify against supported versions/engines/CLIs.

### Step 6 — Standardize Tool Profiles

Semgrep included files/rules; CodeQL database/query packs; ZAP approved contexts/roles/passive/active bounds. Never allow service configs to expand ROE.

### Step 7 — Standardize Evidence Contracts

Source SHA/build digest/rule revision, expected/actual scope, diagnostics, raw reports, canonical cases, reviewer verdicts, and tool feedback. Missing reports never become empty findings.

### Step 8 — Set Quality and Security Gates

Quality validates source/tool/coverage/reports; security evaluates TPs/urgent unknowns/waivers/risk policies. Test false-allow/false-block fixtures, skipped scans, and expired waivers.

### Step 9 — Author SOPs and Runbooks

Cover onboarding, finding reviews, scanner outages, ZAP stops/cleanup, risk acceptance, release decisions, rule upgrades, and rollbacks. Every runbook specifies trigger/owner/evidence/safe actions/stop/escalation/close.

### Step 10 — Execute A/A, Paired, and Shadow Runs

Test baseline stability, old/new rules on identical source, retention of previously confirmed critical TPs, FPs, and PR p95. Never swap required gates before shadow sign-off.

### Step 11 — Canary Then Roll Out in Waves

Select representative repos, verify CI permissions and tool capabilities, publish migration notes, train service owners, and monitor drift/overdue items/waivers. Rehearse rollbacks.

### Step 12 — Measure and Maintain

Track adoption, valid assessments, source/DAST coverage, normalized TP/FP/Unknowns, release gate accuracy, fix verification, scanner restore time, runbook utility, and exception expiries. Schedule policy/rulepack reviews around risk and change.

### 24.1. Wave Completion Criteria

~~~text
[ ] Approved versions and owners pinned
[ ] Expected scanner capabilities verified
[ ] Required source/build/route scope validated
[ ] Positive/negative and failure-mode fixtures passed
[ ] Quality gate blocks missing scanner evidence
[ ] Security gate handles confirmed/unknown/waiver cases
[ ] DAST ROE and safe-stop requirements satisfied or gap declared
[ ] No unacceptable critical TP regression
[ ] Documentation and support runbooks published internally
[ ] Rollback tested and audit references retained
~~~

A wave may be marked `PARTIALLY_ADOPTED` if scope gaps persist; never report COMPLETED to "prettify dashboards" before full assessments run validly.

## 25. 12-Step PoC: Shared Standards from Rules to Release Decisions

This PoC uses **synthetic Java/JS repositories, isolated test fixtures, and a test CI environment**. You do not need production scans or live deployments to verify **policies, normalization, and governance controls**. If a scanner is unavailable or unsupported, run corresponding steps on **sanitized fixture reports** and mark `TOOL_EXECUTION_NOT_TESTED`; never claim Semgrep/CodeQL/ZAP were live-tested when they weren't.

### Step 1 — Lock Scope and Safety Contract

~~~yaml
# INTERNAL PoC plan — not executable scanner configuration.
poc:
  id: "STANDARDIZATION-POC-001"
  repos: ["synthetic-java-api", "synthetic-js-web", "synthetic-worker"]
  owners: ["appsec", "ci-platform", "service-fixture-owners"]
  allowed_targets: ["isolated-fixture-source"]
  optional_staging: "approved-only"
  prohibited:
    - "unapproved active scanning"
    - "production accounts or customer data"
    - "public third-party targets"
  deliverables:
    - "rule catalog + fixtures"
    - "profiles + capability matrix"
    - "CI quality/security gate test results"
    - "source/build and report provenance"
    - "runbook and rollback drill evidence"
~~~

### Step 2 — Author Canonical Rule Entries

Write at least one **Semgrep Java pattern-review rule**, one CodeQL query/config profile if supported, and one passive ZAP staging profile only with an ROE. Every entry defines owner, category, version, engine compatibility, TP/FP expectations, runbook, and known limitations.

### Step 3 — Build Positive/Negative Fixtures

Examples:

~~~text
JAVA-SQL-POS: untrusted request input into unsafe SQL construction
JAVA-SQL-NEG: prepared statements with parameter binding
JAVA-AUTHZ-POS: missing tenant ownership check
JAVA-AUTHZ-NEG: correct principal-object restriction
JS-XSS-POS: unsafe HTML sink for controlled untrusted input
JS-XSS-NEG: appropriate contextual encoding/safe DOM API
CFG-NEG: fake credential in nondeployed test fixture
CI-FAIL: scanner missing report / wrong SHA / expired waiver
~~~

Expected labels must be **locked upfront**, independent of scanner guesses. Add holdout variants to catch rule overfitting.

### Step 4 — Verify the Semgrep Ruleset

Using pinned engines/versions where available, run over **owned fixtures**. Check rule syntax, loaded rule IDs, actual files, positives/negatives, and parser warnings. Rules flagging API calls without verifying untrusted inputs earn `CANDIDATE_FOR_REVIEW`, never automatic TP.

### Step 5 — Verify CodeQL Database/Queries

On a Java fixture with modules `api`, `domain`, and `payment`:

1. Use an approved JDK/build.
2. Verify source SHA and actual extracted modules.
3. Run the reviewed query pack against the compatible database.
4. Inspect query diagnostics, result paths, and SARIF integrity.
5. Fault-inject a missing `payment` module; expect `INCOMPLETE` full assessment.

Not every CodeQL setup shares identical build-mode/language support; if a combination is unavailable, mark `NOT_SUPPORTED/NOT_TESTED` and block false claims.

### Step 6 — Verify the ZAP Profile If ROE Permits

Use an isolated staging fixture:

- Approved targets/paths/methods and passive mode.
- Synthetic user A/B, `/api/me` identity positive controls.
- Protected route requests actually reaching the application handler.
- No active scanning without separate authorization.
- Repeated 429/5xx/out-of-scope triggers safe stop.
- Redacted HTTP history and cleanup evidence.

Without an approved ROE, record `DAST_NOT_EVALUATED`—never substitute an out-of-scope URL.

### Step 7 — Test the Normalized Evidence Schema

Parsers must preserve:

~~~text
source SHA / artifact digest
tool and rule/query revision
planned vs actual scope
original rule ID / file/line or HTTP request
raw observation ID and canonical case ID
technical verdict and reviewer evidence
assessment quality state and report integrity
risk policy revision and release decision
~~~

When SARIF contains multiple `runs[]`, parse all required runs; duplicate retries must not generate duplicate canonical bugs.

### Step 8 — Test the Quality Gate

Run fixtures:

~~~text
Valid scan with no blocking cases      → VALID
Semgrep rule download failure         → INCOMPLETE
CodeQL required module absent         → INCOMPLETE
Wrong current source SHA              → INCOMPLETE
Missing/empty fabricated report       → INCOMPLETE
SARIF expected run not parsed         → INCOMPLETE
ZAP only reaches HTML login           → PROTECTED_NOT_EVALUATED
~~~

Gates can surface **valid targeted findings** despite incomplete full scope, without marking the entire assessment complete.

### Step 9 — Test Security Policy Replay

Using labeled normalized findings:

~~~text
Confirmed critical and open           → BLOCK
Reviewed FP exact case                → not block that case
Urgent unreviewed auth candidate      → REVIEW_REQUIRED
Valid clean evaluated scope           → ALLOW_IN_SCOPE
Risk acceptance with valid expiry     → apply approved policy and controls
Expired waiver                        → REVIEW/BLOCK
Critical TP + missing scan            → retain BOTH reasons
~~~

Never auto-assign `ALLOW` to unknowns or tool errors. Policy evaluators must record reason codes and owners.

### Step 10 — Shadow Baseline vs. Candidate Versions

Run old R1 and candidate R2 on **identical source/engine/scope** where supported. Compare retained/new/lost TPs, introduced/resolved FPs, source coverage, and p95 runtime. Pin rulepack/policy revisions per run; never rely solely on lower raw alert counts.

### Step 11 — Canary and Rollback Drill

Apply the reviewed template revision to 2–3 diverse synthetic canary repositories. Intentionally inject one lost high-impact TP or CodeQL extraction failure; expect HOLD. Practice restoring the previously approved revision and verify **genuine cases newly found by R2 remain tracked for triage**.

### Step 12 — Evaluate the PoC Scorecard

~~~text
PoC ID, owners and approved boundaries:
Tool/engine versions actually executed vs not tested:
Canonical rules/query packs and fixture labels:
Source SHA/build identity and actual coverage:
Semgrep/CodeQL rule/query execution diagnostics:
ZAP ROE/target/auth/safe-stop evidence when applicable:
Normalized schema and multi-run parser checks:
TP/FP/Unknown/Not Evaluated and ground-truth limitations:
Quality/security gate false allow and false block tests:
New/lost critical TP and review burden:
Reusable template provenance, owner docs and compatibility:
Rollback drill outcome:
Unresolved gaps, next action/owner/due:
Decision: ADOPT / REVISE / HOLD / REJECT
~~~

**A PoC succeeds** when the shared template yields **explainable, scope-controlled outcomes that prevent fake PASSes and support recovery**, not when every tool prints green.

### 25.1. Mandatory Template Fault-Injection Suite

| ID | Fixture Fault Injection | Expected |
| --- | --- | --- |
| F01 | Semgrep rulepack fails to load | Required quality fail |
| F02 | CodeQL database missing payment module | Full-scope INCOMPLETE |
| F03 | CodeQL query timeout | No false clean |
| F04 | SARIF has 3 runs, parser reads only first | Normalizer test fails |
| F05 | Report has stale source SHA | Provenance mismatch |
| F06 | Scanner exit failure converted into empty `[]` | Reject fabricated zero-result |
| F07 | Critical TP lost after rule update | Hold/rollback |
| F08 | Suppression covers all of `src/**` | Unauthorized drift fail |
| F09 | Expired accepted-risk waiver | Review/block per approved policy |
| F10 | Untrusted PR edits security baseline | Required independent check remains |
| F11 | ZAP sees only login page | Protected scope NOT_EVALUATED |
| F12 | ZAP 429/5xx, operator tries continuing | Safe stop and partial |
| F13 | Code scanning host upload 403 | Local findings preserved, delivery gap |
| F14 | Finding line number shifts | Canonical case retained after review |
| F15 | Two different SQL sinks same CWE | No unsafe false merge |
| F16 | ZAP profile tries out-of-scope URL | Reject before request |
| F17 | Roll back rulepack R2→R1 | True new cases remain tracked |
| F18 | Partial scan with confirmed TP | Both quality and security reasons |

Inject faults strictly into **synthetic code, test CI, and owned staging**, never breaking real workflows or crossing ROE.

### 25.2. What the PoC Does Not Prove

- Does not guarantee identical rule precision/recall across all codebases.
- Does not guarantee production runtime safety merely because SAST fixtures pass.
- Does not prove full DAST coverage with one user/role in multi-tenant apps.
- Does not replace compliance reviews or threat modeling.
- Does not prove templates work across every runner, version, or plan.
- Does not authorize bypassing production security governance.

A PoC provides **evidence to guide scaling decisions**, not a certificate of application security.

## 26. 26 Practical Scenarios (A–Z) and Suggested Solutions

In each scenario, state **which layer must change (rule, tool profile, policy, CI, runbook), which evidence is required, who holds authority, and what must not be claimed**.

### Scenario A — Each Repo Has Different Semgrep YAML

Two Java repos share a framework, yet one disables all injection rules.

**Guidance:** Inventory and reconcile against the approved catalog/profile pins; review exception scope and owners. Never copy a "green" repo's YAML everywhere while ignoring capability/threat models; use shared baselines plus reviewed extensions.

### Scenario B — Changing Severity Causes Mass PR Failures

Rule semantics stay identical, yet the mapper upgrades Medium→Critical across 200 results.

**Guidance:** This is a **policy mapping change**, not 200 new vulnerabilities. Version the mapping and replay labeled gate decisions; review impact/capacity instead of editing rules to force throughput.

### Scenario C — New Semgrep Rule Floods FPs

A rule flags a dangerous API call even when arguments are constants.

**Guidance:** Build negative safe fixtures and positive vulnerable controls, tune the rule, and compare R1/R2 on identical source. Keep in shadow while refining; never globally suppress critical paths.

### Scenario D — CodeQL Reports Zero Post-Upgrade

The Java database omits `payments`, yet SARIF is valid.

**Guidance:** `INCOMPLETE` full assessment. Fix build/extraction and re-run queries. UI zero does not mean zero bugs; preserve any local findings.

### Scenario E — ZAP Hits Only the Login Page

Automation reports HTTP `200`, yet protected APIs went uncalled.

**Guidance:** Verify `/api/me` fixture identity, actual handler reachability, and owned roles. Mark protected scope `NOT_EVALUATED`; never claim DAST clean.

### Scenario F — Batch Repo Lacks an HTTP API

A policy demands every service run ZAP.

**Guidance:** Use an asset-fit profile; document `N/A` for lacking an HTTP surface while keeping applicable SAST/config checks. Never fake an empty ZAP run just to satisfy compliance KPIs.

### Scenario G — Developer Adds Broad Ignore

A PR changes ignored paths to `**/*` to speed up scanning.

**Guidance:** Block the unauthorized change; require coverage owner and security review. Global ignores are not performance tuning; protect required configs against untrusted PRs.

### Scenario H — Scanner Job "Succeeds" Without a Report

A CI wrapper writes an empty JSON when rule downloads fail.

**Guidance:** Validate quality independently across execution, loaded rules, scope, and report integrity; mark `INCOMPLETE/BLOCK` per policy, never zero findings.

### Scenario I — Rulepack `latest` Tag Mutated

Re-running an old SHA with a newer rulepack yields different reports.

**Guidance:** Pin immutable ruleset revisions and scanner digests, recording policy/normalizer versions; mutable tags do not provide provenance.

### Scenario J — Semgrep and CodeQL Flag the Same SQLi

Two observations generate two separate remediation tickets in the tracker.

**Guidance:** Perform semantic canonical matching on root cause and source→sink with reviewer evidence; keep both original observations without double-counting the vulnerability.

### Scenario K — Two Distinct Sinks with Same CWE Get Merged

A normalizer groups findings solely by CWE-89 and file path.

**Guidance:** False merges can hide independent bugs. Match source/sink/call-path/root cause, keeping uncertain cases separate until reviewed.

### Scenario L — Active ZAP Auto-Enabled on PRs

A workflow lets fork PRs supply target URLs while using privileged DAST credentials.

**Guidance:** Severe authorization and ROE violation. Isolate DAST into trusted staging workflows, allowlist exact staging targets, protect secrets, and ban active scans without explicit approval.

### Scenario M — Sanitizer Model Change Drops 50 Alerts

A helper only trims strings, yet CodeQL models it as an SQL sanitizer.

**Guidance:** Run known-vulnerable positive tests, same-source regressions, and critical TP retention checks. Hold/roll back the model if TPs drop; falling counts are not code fixes.

### Scenario N — Multi-Run SARIF

A normalizer reads only `runs[0]`, silently dropping query results from subsequent runs.

**Guidance:** Schema/coverage regression. Test parsers against multi-run SARIFs and all intended rules; mark ingestion invalid rather than treating missing runs as clean.

### Scenario O — Teams Handle Waivers Inconsistently

One team auto-renews exceptions while another requires reviewer signatures.

**Guidance:** Enforce a central exception schema, scope, approvers, expiries, and audits. Ban auto-renewal; keep risk acceptance and reviewed FP technically distinct.

### Scenario P — PR Policy Scans Only Changed Files

A release lead claims this replaces full CodeQL.

**Guidance:** Quick PR checks and full required source obligations cover different scopes. Require valid full assessments per freshness/source identity or approved risk decisions—never conflate them.

### Scenario Q — ZAP Hits 429s

Staging returns repeated rate limits; the operator raises concurrency to finish faster.

**Guidance:** Stop per ROE, mark `PARTIAL_SAFE_STOP`, and notify the staging owner. Never override rate/traffic budgets for dashboard goals.

### Scenario R — CodeQL Errors Yet Host Upload Succeeds

CodeQL's database missed a module, yet GitHub ingests the SARIF cleanly.

**Guidance:** Ingestion success ≠ analysis completeness. Quality gates must inspect diagnostics and planned scope rather than UI green badges.

### Scenario S — New Rule Catches More TPs Yet Loses an Old Critical

Candidate rule R2 boosts overall benchmark recall while dropping a confirmed auth weakness.

**Guidance:** Critical TP retention guardrail failed; keep R1 required, keep R2 in shadow/tuning, and record genuine newly detected findings.

### Scenario T — 35 Repos Scan Simultaneously, Jamming Runner Queues

Weekly full jobs need 630 runner-min on a 500-minute budget.

**Guidance:** Plan capacity, concurrency, cadence, and budget approvals; never silently skip scans. Surface overdue statuses and last-valid freshness when targets lag.

### Scenario U — Finding Suppressed Without Expiry

A developer says "this code is fine, ignore it forever."

**Guidance:** Require case-specific evidence, reviewed rationales, owners/expiries/review triggers, and expiry audits. If it's a true TP, use risk acceptance rather than FP.

### Scenario V — Runbook Documents Deprecated CLI Flags

After a tool upgrade, wiki flags no longer exist, prolonging CI outages.

**Guidance:** Version docs/changelogs/owners with tested command examples; update runbooks alongside tool/rule releases with validated recovery steps.

### Scenario W — Feature Flag Makes an API Unreachable

Staging ZAP misses an endpoint because a flag is off, even though vulnerable source exists.

**Guidance:** Mark runtime coverage `N/A`/`NOT_EVALUATED` for that target state without declaring source safe. Track threat model/release conditions and build approved flag-on staging fixtures if needed.

### Scenario X — PR Passes Despite Skipped Required Scanner

A developer edits the workflow so the job runs only on the default branch.

**Guidance:** Require independent gates verifying obligations/triggers, not just tool exits. Lock CI policies via branch protection, fork trust boundaries, and release reviews.

### Scenario Y — 100% Adoption, Nobody Triages Findings

Every repo copied the workflow, while unknown backlogs grow monthly.

**Guidance:** Adoption ≠ assurance. Enforce service-owner routing, Q0/Q1 SLAs, verified remediations, rule quality, and reviewer capacity; dashboards must highlight unknown age.

### Scenario Z — Incident Hits During a Rulepack Upgrade

The organization must roll back a detector that just uncovered a genuine SQLi.

**Guidance:** Restore the approved baseline to safeguard required coverage, **retain the newly detected genuine case in the registry**, triage/remediate it, and run a postmortem on runbooks/canaries/failure tests. Never erase security evidence when rolling back configs.

## 27. Acceptance Checklist for Shared Rules, Configs, and Runbooks

### 27.1. Asset Scope, Owners, and Capabilities

- [ ] Eligible repositories/services have owners and business criticality.
- [ ] Source language/framework/build/deployment metadata is current.
- [ ] Security-sensitive auth/payment/tenant/data surfaces classified.
- [ ] Minimal/enhanced/specialized profile chosen by asset type.
- [ ] Semgrep engine/mode and query capabilities backed by evidence.
- [ ] CodeQL language/build/database/query capabilities verified.
- [ ] ZAP HTTP surface, staging, ROE, roles/contexts, and add-ons captured in a capability matrix.
- [ ] N/A kept separate from NOT_EVALUATED with rationale and approvals.
- [ ] Required source/modules/routes documented before runs.
- [ ] Scope edits cannot silently disable critical controls.

### 27.2. Rule Catalog, Schemas, and Governance

- [ ] Every rule/query has a unique ID, owner, and clear description.
- [ ] Languages, target frameworks, and explicit applicability documented.
- [ ] Detection goals and source/sink/sanitizer assumptions recorded.
- [ ] Rulepack/query pack/engine versions pinned with changelogs.
- [ ] Positive and negative fixtures exist for major rule families.
- [ ] Old confirmed critical TPs preserved as regression controls.
- [ ] Repeated repo configurations trace back to one canonical approved revision.
- [ ] Custom rules/extensions reviewed/approved without silent drift.
- [ ] Native severity separated from mapped priority and technical verdict.
- [ ] Rules list known FP/FN contexts and triage runbook references.
- [ ] Experimental rules never automatically become required blocking controls.
- [ ] Breaking changes include migrations and rollbacks.

### 27.3. Semgrep

- [ ] Required Semgrep rules genuinely load and execute.
- [ ] Source SHA is exact and actually evaluated files are known.
- [ ] Ignore patterns carry owner/justification/coverage reviews.
- [ ] JSON/report parsing drops no results or locations.
- [ ] Pattern rules never equate an API match directly with exploitability.
- [ ] Taint/data-flow modes evaluated per supported version/plan.
- [ ] False-positive tuning preserves known vulnerable fixtures.
- [ ] Rule updates undergo paired replay on identical source where feasible.
- [ ] Rulepack upgrades cannot pass silent scan failures.

### 27.4. CodeQL

- [ ] Required languages and build modes supported on runners.
- [ ] Code databases match exact source commits and build identities.
- [ ] Expected modules reconciled against extracted modules.
- [ ] Query pack dependencies/revisions/required queries recorded.
- [ ] Query timeouts/errors and model assumptions reviewed.
- [ ] SARIF integrity/schema and all intended runs parsed.
- [ ] Source/sink/guard traces linked to reviewer context.
- [ ] Findings vanishing after query updates never automatically marked fixed.
- [ ] Host ingestion/upload outcomes tracked separately from local analysis.

### 27.5. OWASP ZAP and Authorization Boundaries

- [ ] ROE specifies owners, hosts/paths/methods/roles, modes, and time windows.
- [ ] ZAP version, add-ons, and browser/driver capabilities verified.
- [ ] Staging targets match deployed artifacts/source identities.
- [ ] Test accounts/objects use authorized synthetic fixtures.
- [ ] `/api/me` positive auth baseline passes where applicable.
- [ ] `200` HTML login never counted as a protected route.
- [ ] WAF `403` never cited as proof of application authorization.
- [ ] Passive vs. active scans separated; active requires approval.
- [ ] Request budgets, rates, stops, and cleanup defined.
- [ ] Out-of-scope redirects, 429s, 5xxs, or unplanned mutations trigger stops.
- [ ] Reports redacted with restricted access controls.
- [ ] Services lacking HTTP surfaces marked N/A with rationale, never faked scans.

### 27.6. CI Templates, Quality Gates, and Security Gates

- [ ] PR/main/release/staging/periodic obligations separated.
- [ ] Required checks protected against unreviewed untrusted PR edits.
- [ ] Runner tool versions/digests/caches carry provenance.
- [ ] Least-privilege permissions; secrets withheld from untrusted forks.
- [ ] Reports bind to exact source SHAs and current runs.
- [ ] Execution/coverage quality checks more than exit codes.
- [ ] Failed/skipped/partial/missing reports never become empty results.
- [ ] Quality gates and risk gates output distinct statuses and reasons.
- [ ] Confirmed blocking issues preserved even when quality fails.
- [ ] Urgent unknowns and expired waivers follow REVIEW/BLOCK paths.
- [ ] Valid zero alerts claim cleanliness strictly within evaluated scope.
- [ ] Policy decision replays test false-allow and false-block fixtures.
- [ ] Required full scans enforce freshness and last-valid evidence.
- [ ] Report integrity/ingestion and source-to-deployment mappings preserved.

### 27.7. Exceptions, Triage, and Fix Verification

- [ ] Technical verdicts (TP/FP/Unknown) separated from workflow dispositions.
- [ ] Canonical cases retain raw observations and root-cause evidence.
- [ ] Cross-tool duplicates never double-count remediations.
- [ ] Two distinct sinks with the same CWE never falsely merged.
- [ ] Reviewed FPs record rationale, reviewer, evidence, and reopen triggers.
- [ ] Accepted risks represent confirmed issues with approvers and expiries.
- [ ] Assessment waivers never equal security clean.
- [ ] Suppressions use narrow scope, owners, expiry/review, and audits.
- [ ] Missing/expired exceptions surfaced and enforced.
- [ ] Fixes verified on exact source/build/deployment with required controls.
- [ ] Unknown findings carry owners/due dates rather than bulk dismissals.
- [ ] Q0/Q1 high-impact cases governed by SLAs and escalation.

### 27.8. Runbooks and Operational Incidents

- [ ] Getting-started guides bring new repos to a first valid scan.
- [ ] Triage playbooks provide reviewer questions and TP/FP/Unknown examples.
- [ ] Scanner failure runbooks classify failure layers and recovery steps.
- [ ] ZAP runbooks document safe stops, cleanup, and ROE.
- [ ] Release risk SOPs define approvers and decision logic.
- [ ] Rule-change processes cover version migration, canaries, and rollbacks.
- [ ] SOPs define triggers, owners, evidence, safe actions, stops, escalation, and closure.
- [ ] Docs never expose credentials, tokens, or PII.
- [ ] Doc versions/changelogs evolve alongside tool/profile versions.
- [ ] Broken/obsolete commands caught via reviews/tests.
- [ ] Support responsibilities never sit indefinitely on one person.

### 27.9. Rollout, Metrics, and Long-Term Upkeep

- [ ] Pilots run both valid scans and injected failure tests.
- [ ] Shadow runs never replace required gates before approval.
- [ ] Canaries represent diverse languages, builds, scopes, and risk tiers.
- [ ] TP retention, FP load, and scan latency guardrails tested.
- [ ] Rollback drills documented and preserve genuine new findings.
- [ ] Repos version-pinned rather than pointing at mutable `latest` tags.
- [ ] Adoption rates calculated over eligible repositories.
- [ ] Valid completion calculated over due required obligations.
- [ ] Partial/failed/NOT_EVALUATED runs stay visible on dashboards.
- [ ] Rule drift, exception expiries, and source coverage monitored.
- [ ] PR feedback p95 measured across comparable valid runs.
- [ ] Triaged TP/FP/Unknowns and time-to-fix-verified tracked with real data.
- [ ] When KPIs show dropping alerts, check scope/rule/normalizer changes.
- [ ] Every material gap has an owner, decision, and next due date.
- [ ] Never claim "everything is secure" while unresolved high-risk gaps persist.

## 28. References and Version-Verification Principles

These references help verify **principles, syntax, and capabilities** when turning examples into real implementations. They do **not** claim current CLIs, add-ons, SaaS plans, workflows, or APIs were live-tested here. All JSON/YAML/policy schemas marked *internal* require implementing dedicated validators.

1. [Semgrep Documentation](https://semgrep.dev/docs/) — CLI, rules, scanning modes, CI, and version-specific limits.
2. [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview/) — rule syntax, metadata, pattern design, and tests.
3. [Semgrep CI Overview](https://semgrep.dev/docs/semgrep-ci/overview/) — CI integrations and execution modes by plan/version.
4. [Semgrep Rule Testing](https://semgrep.dev/docs/writing-rules/testing-rules/) — positive/negative fixture methodology.
5. [CodeQL Documentation](https://codeql.github.com/docs/) — code databases, language support, queries, and query packs.
6. [CodeQL CLI Manual](https://docs.github.com/en/code-security/codeql-cli/codeql-cli-manual) — CLI operations, database creation, and analysis.
7. [CodeQL Query Writing](https://codeql.github.com/docs/writing-codeql-queries/about-codeql-queries/) — model/query semantics.
8. [GitHub Code Scanning](https://docs.github.com/en/code-security/code-scanning) — alerts, SARIF, repository integration.
9. [CodeQL Configuration Options](https://docs.github.com/en/code-security/code-scanning/creating-an-advanced-setup-for-code-scanning/customizing-your-advanced-setup-for-code-scanning) — customizing queries across Actions/CLI.
10. [OASIS SARIF 2.1.0](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) — `runs`, `results`, locations, rule metadata, fingerprints.
11. [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — modes, proxy, reports, and add-ons.
12. [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — automation jobs, env/contexts per installed version.
13. [OWASP ZAP Baseline Scan](https://www.zaproxy.org/docs/docker/baseline-scan/) — packaged passive-oriented scan behavior.
14. [OWASP ZAP Passive Scan Rules](https://www.zaproxy.org/docs/desktop/addons/passive-scan-rules/) — passive rule capabilities and limitations.
15. [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — runtime testing, auth/session/authorization.
16. [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — security controls and expected properties.
17. [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) — source code verification and root causes.
18. [OWASP SAMM](https://owaspsamm.org/) — verification governance, maturity, and program improvement.
19. [NIST SSDF SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) — secure software development, verification, and remediation practices.
20. [FIRST CVSS](https://www.first.org/cvss/) — severity context; neither scanner confidence nor business priority.
21. [FIRST EPSS](https://www.first.org/epss/) — CVE-focused probability signals; do not apply arbitrarily to raw SAST findings.
22. [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) — exploited CVEs requiring asset/applicability verification.
23. [GitHub Actions](https://docs.github.com/en/actions) — workflow permissions, required checks, reusable workflows.
24. [GitLab CI/CD](https://docs.gitlab.com/ci/) — templates, pipelines, artifacts, permissions, and scheduling.
25. [Jenkins Pipeline](https://www.jenkins.io/doc/book/pipeline/) — Jenkins shared libraries, pipeline checks, and failure handling.
26. [SLSA](https://slsa.dev/) — provenance, build integrity, and supply-chain practices.
27. [NIST Engineering Statistics Handbook](https://www.itl.nist.gov/div898/handbook/) — sampling and experimental comparisons when evaluating detectors.

### 28.1. Verification Required in Your Real Organization

- Semgrep version/engine supports required rule syntax, taint modes, metadata, and output schemas.
- CodeQL language/build query packs compile and databases achieve actual coverage.
- SARIF parser/host ingests all intended runs and reports current SHAs.
- ZAP core/add-ons/drivers support chosen passive/authentication/crawler jobs.
- ZAP target/ROE/methods/roles are approved, staging is healthy, and cleanup has an owner.
- CI platform permissions/required checks/secret restrictions fit forks and branch protections.
- Policy-as-code evaluators pass false-allow/false-block regression tests.
- Runbook commands match exact tool CLI versions and documented recovery paths.
- Rulepack/candidate updates retain known critical positives.
- Reports/HTTP histories containing sensitive data undergo redaction and policy-compliant ACL/retention.

### 28.2. Do Not Treat This Document as Compliance Certification

Use standard references to pick controls and review technical requirements. **Never** treat the 0–30–60–90-day windows, rule severities, CI gate rules, request budgets, or sample percentages here as mandatory NIST/OWASP/SARIF requirements. They are **illustrative figures, contracts, and assumptions** to calibrate against your threat model, legal/contractual obligations, risk owners, and tool versions.

## 29. Key Takeaways

**Standardizing shared rules, configuration templates, and operational runbooks does not mean copying one YAML file across repositories.** It means engineering **a reproducible, auditable contract**: asset inventories and capability matrices; a **rule/query catalog** with owners, stable IDs, positive/negative fixtures, versions, limitations, and rollbacks; **Semgrep and CodeQL** evaluated within exact source/build/query scopes; **ZAP** confined to authorized staging under ROE with positive authentication baselines; **CI templates** enforcing least-privilege permissions, provenance, and normalized result schemas; an **assessment quality gate** separated from the **security/risk gate**; **suppressions/waivers** backed by evidence, authority, narrow scope, and expiry; **runbooks** specifying triggers, safe actions, stops, escalation, and recovery; and rollouts via **A/A, paired replay, shadow, canary, metrics, and rollback drills**. Each repo pins an owned profile while choosing specialized profiles per threat model; **justified N/A differs from NOT_EVALUATED**. New rules cutting alerts do not prove safer code; failed scanners must never yield zero findings; accepted risk is not FP; login-only ZAP reports do not certify clean APIs; and rolling back scanners never erases genuine findings. The true success of an adoption roadmap is **teams sharing understanding and execution across detection, verification, remediation, risk governance, and tool recovery**, strictly within authorized assets and scope—not every pipeline flashing a green icon.
