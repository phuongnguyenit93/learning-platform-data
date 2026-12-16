# Blocking New Violations and Planning Risk-Based Debt Reduction

In the **Legacy Project Adoption** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, the biggest challenge when bringing static analysis into a long-lived Java codebase is usually not turning on the tool, but **handling the accumulated volume of alerts without disrupting development or letting quality debt keep growing**.

A project may have thousands of findings after the first scan: potential null dereferences, resource leaks, API misuse, SQL injection, code smells, style conventions, and warnings caused by unmodeled frameworks/libraries. Requiring everything to be fixed before merging can paralyze the team or drive them to turn off rules. Accepting all warnings indefinitely lets quality continue eroding while new bugs hide inside the old backlog.

A practical strategy has two parallel goals:

- **Block new violations:** every new change must satisfy the chosen quality thresholds; new findings breaching policy must not silently enter the main branch.
- **Reduce existing debt by risk:** record, classify, prioritize, and fix old findings based on impact, exploitability, exposure, confidence, and remediation cost.

This strategy is often called **ratcheting** or a *quality ratchet*: standards never slide backward as the project moves forward. Baselines establish the backlog at a milestone; quality gates control changes; backlogs/risk registers organize work on known issues. Those mechanisms must be used for their proper purposes, with owners, deadlines, and evidence.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a legacy project should not be required to fix all findings before adopting static analysis.
2. Distinguish **baseline**, **new-finding gate**, **suppression**, **risk acceptance**, and **remediation backlog**.
3. Establish an auditable baseline milestone from a specific source snapshot, tool versions, rulesets, and scan scope.
4. Build a quality ratchet to block new findings by rule/severity/issue family.
5. Classify the backlog by severity, exploitability, exposure, asset criticality, confidence, and remediation cost.
6. Prioritize bugs with real data-flow paths—such as HTTP input reaching a SQL sink—alongside bugs that can cause outages or data loss.
7. Plan debt reduction in waves with owners, deadlines, and completion criteria.
8. Integrate policies into IDE, Gradle/Maven, and CI while still distinguishing incomplete scans from clean scans.
9. Manage exceptions, suppressions, and risk acceptances with rationale, accountable owners, and expiration dates.
10. Measure trends in new findings, resolved findings, risk-tiered debt, and the quality of the analysis process itself.

## 2. Why Do Legacy Projects Need a Phased Approach?

Suppose a Java application has run for many years. The first scan yields:

~~~text
Critical:     12
High:        185
Medium:      760
Low:       1,900
Total:     2,857
Modules:       24
~~~

These are **hypothetical figures**. If you immediately set a quality gate of "zero findings of any kind," every branch may fail, even a change fixing a minor UI glitch. The team may react by:

- Disabling the analyzer altogether;
- Excluding entire modules with many warnings;
- Adding all findings to a baseline without review;
- Suppressing broadly at package or class level;
- Losing trust in the dashboard because of alert overload.

The tool then exists in the build without delivering value.

An alternative approach starts by **measuring the current state**, then locking debt so it cannot grow further. Old findings are addressed in high-risk batches, while new changes must follow policy from the outset.

### 2.1. Two Parallel Workstreams

| Workstream | Goal | Key Question | Output |
|---|---|---|---|
| **Quality ratchet** | Prevent new debt | Does this PR add findings violating policy? | Gate `PASS`/`FAIL`/`INCOMPLETE` |
| **Debt reduction** | Shrink existing debt | Which findings come first and who owns them? | Backlog with owner, priority, deadline |
| **Risk governance** | Manage residual risk | Which findings are temporarily accepted, by whom, until when? | Audited approval/exception |
| **Analysis operations** | Ensure trustworthy results | Did the scan finish on the right scope and artifacts? | Scan manifest, status, reports |

Never replace all four streams with a single metric. For instance, `new findings = 0` does not mean the backlog shrank; "backlog down 20%" does not prove new PRs are not introducing bugs.

## 3. Distinguishing Baseline, Gate, Suppression, and Risk Acceptance

These concepts are often lumped under one word—"ignore"—yet carry distinct meanings.

| Mechanism | Function | Does the Finding Still Exist? | Does It Make Code Safer? |
|---|---|---|---|
| **Baseline** | Milestone identifying known findings | Yes | No |
| **New-finding gate** | Blocks new findings per policy | Possibly | Prevents new debt; does not fix bugs by itself |
| **Suppression** | Hides or skips a finding in a scope | May remain untouched in code | No |
| **Risk acceptance** | Authorizes residual risk under governance | Yes | No; only governs temporary retention |
| **Remediation** | Fixes the cause behind the finding | May vanish on re-scan | Potentially, if fixed properly |
| **Exclusion** | Omits part of code/rules from analysis | Unobserved in that scan | No |

### 3.1. A Baseline Is a Backlog Snapshot

A baseline records existing findings at a defined milestone. On every subsequent scan, the system compares current findings against the baseline to distinguish:

- **Existing:** current finding matches a known finding;
- **New:** current finding is absent from the baseline;
- **Absent/not matched:** baseline has a record yet the current scan no longer matches it;
- **Uncertain:** insufficient information to tell due to partial scans, changed fingerprints, or different scopes.

An unmatched finding **is not automatically fixed**. A module might be excluded or the scanner might not have finished.

### 3.2. A New-Finding Gate Is a Policy for Changes

Gates usually focus on new findings introduced by a PR or commit. For example:

- Disallow new High/Critical SQL injection;
- Disallow new null dereferences in the payments module;
- Disallow increases in new resource leaks;
- Require complete scans across all mandatory modules;
- Allow limited new Low findings during a transition period, while tracking and capping them.

Policy must specify **new relative to which baseline**, which ruleset, which scope, and which severity mapping.

### 3.3. Suppression Is Not Remediation

For example:

~~~java
@SuppressWarnings("unchecked")
List<String> names = (List<String>) legacyValue;
~~~

The annotation may tell a checker to skip the unchecked cast warning in the applicable scope, yet does not verify whether runtime data is actually a `List<String>`. Suppression is reasonable only with a specific rationale, narrow scope, and review evidence. Never use broad annotations to blanket-hide all warnings in a class/package.

### 3.4. Risk Acceptance Is a Governance Decision

If a real finding cannot be fixed immediately, risk acceptance must record:

- Description of the risk and affected scope;
- Reason remediation is deferred;
- Accountable owner;
- Authorized approver;
- Temporary compensating controls;
- Expiration date or re-review milestone;
- Conditions revoking approval.

A baseline does not automatically grant approval. An old finding may still require risk acceptance, especially with high exposure and severe impact.

## 4. Setting a Quality Ratchet: Standards Never Slide Backward

A good ratchet sets rules so **new changes never make things worse**, then gradually tightens policy as debt declines.

~~~mermaid
flowchart TD
    A["Lock baseline and scan scope"] --> B["Developer opens PR"]
    B --> C["Run source/compiler/bytecode analysis"]
    C --> D{"Scan complete with right inputs?"}
    D -->|No| E["INCOMPLETE: block or require handling"]
    D -->|Yes| F["Normalize findings"]
    F --> G["Match baseline and exceptions"]
    G --> H["Count new findings per policy"]
    H --> I{"Gate violated?"}
    I -->|Yes| J["FAIL: fix or request controlled exception"]
    I -->|No| K["PASS: merge per policy"]
    K --> L["Update reports and backlog"]
~~~

The diagram illustrates logical sequence. Specific tools may process suppressions before or after baselining, yet must define this consistently to avoid miscounting.

### 4.1. Gates Do More Than Count Warnings

A gate can simultaneously check:

- **Completeness:** did the scanner run across the entire mandatory scope?
- **New critical/high:** do new findings exceed thresholds?
- **Severity policy:** are there new findings in strictly prohibited issue families?
- **Debt non-increase:** did total backlog grow, if policy forbids it?
- **Exception validity:** are exceptions still valid and properly scoped?
- **Report validity:** does the report parse cleanly and match the commit/artifact?

Never use `newFindings == 0` as the sole condition if a scanner was skipped. On missing bytecode, missing reports, or timeouts, the outcome must be **INCOMPLETE/UNKNOWN**, not PASS.

### 4.2. Phased Ratchet Levels

| Phase | Example Policy | Objective |
|---|---|---|
| **Observe** | Scan and publish findings, do not block | Understand noise, scope, tool quality |
| **Protect critical** | Block new Critical and mandatory issue families | Prevent new severe risks |
| **Protect high-risk** | Block new High in sensitive modules | Expand guardrails |
| **No new debt** | Block all new findings in stabilized rulesets | Stabilize quality |
| **Reduce existing debt** | Set sprint quotas/targets for backlog | Shrink debt systematically |
| **Tighten policy** | Raise thresholds, cut exceptions, widen coverage | Continuous improvement |

You do not need the same pace for every module. A payment module may need strict gates immediately, while a lower-risk reporting module transitions along a roadmap.

## 5. How Should a Trustworthy Baseline Be Created?

A baseline should never be an unattributed list of findings. It must tie to a reproducible scan.

### 5.1. Lock Snapshot and Configuration

Record:

- Commit/source snapshot;
- JDK and compiler options;
- Dependency lockfile/classpath;
- Analyzer names and versions;
- Ruleset/configuration digest;
- Library/source/sink models;
- Modules, source sets, and generated code;
- Exclusions and suppressions;
- Scan completion status;
- Report schema and fingerprint algorithm.

Example manifest:

~~~yaml
baseline:
  id: "legacy-baseline-2026-01"
  source_commit: "<immutable-commit>"
  jdk: "<pinned-jdk>"
  dependency_lock_digest: "<digest>"
  scope:
    modules:
      - web
      - service
      - persistence
    source_sets:
      - main
  analyzers:
    - name: "ExampleAnalyzer"
      version: "<actual-version>"
      ruleset_digest: "<digest>"
  scan:
    status: "COMPLETE"
    generated_sources: true
    excluded_paths: []
  findings_digest: "<digest>"
  created_at: "<timestamp>"
  owner: "<team-or-role>"
~~~

This is an illustrative structure, not a universal schema. Never create a baseline from partial scans, missing modules, or stale artifacts.

### 5.2. Baselines Must Have Clear Scope

If a baseline covers only the `main` source set, do not apply it as if it covered test classes. If a module is excluded, the report must state it clearly. When adding a module to the scan, newly surfaced findings may be **newly observed** rather than newly introduced into source.

Separate baselines per module/issue family can be used if supported by tooling or workflow; what matters is traceable matching that does not accidentally ignore findings in newly added scope.

### 5.3. Do Not Auto-Update Baselines on Every PR

If every PR can add all new findings to the baseline, the ratchet loses meaning. Baseline updates require:

- Reviewing added/removed finding diffs;
- Identifying the cause of new findings;
- Assigning owner and rationale if retained;
- Proper approval for high risks;
- History/audit logging;
- Never substituting baseline expansion for remediation.

## 6. Building an Inventory of Existing Quality Debt

After baselining, convert findings into a **manageable inventory**, not just a dashboard total.

A backlog record should include:

| Field | Purpose |
|---|---|
| Finding ID/fingerprint | Identify record across scans |
| Tool/rule/version | Know which rule detected it |
| Module/file/symbol | Locate code region |
| Issue family | Nullness, injection, resource, API misuse... |
| Severity and confidence | Alert level/basis |
| Exposure/entry point | Where it is reachable from |
| Impact/asset criticality | Consequence if triggered |
| Trace/evidence | Related path and conditions |
| Owner | Handling team/individual |
| Priority/due date | Ordering and schedule |
| Status | Open, investigating, accepted, fixed, verified |
| Exception/approval | Linked record if any |
| Last verified scan | Which scan confirmed the status |

### 6.1. Status Classification

Separate:

- **Open:** not yet investigated or fixed;
- **Confirmed:** verified as a real issue;
- **False positive:** evidence shows the bug path is infeasible or the rule model does not fit;
- **Needs model/config fix:** analyzer lacks contract/source/sink models or config is wrong;
- **Accepted risk:** temporarily approved;
- **In remediation:** currently being fixed;
- **Fixed pending verification:** code fixed, awaiting scan confirmation;
- **Verified fixed:** fresh scan on the right scope no longer shows the finding, with related checks passing;
- **Not observed:** no longer appears yet cause is unclear.

Do not collapse `False positive`, `Accepted risk`, and `Fixed` into a single `Closed` status. They carry distinct meanings and audit requirements.
## 7. Prioritizing Debt by Risk, Not Just Volume

Analyzer-assigned severity is a helpful signal, yet insufficient for ordering remediation. A Medium finding on a public endpoint handling payment data may outrank a High finding in undeployed test code. Conversely, a High warning with low confidence and no feasible execution path needs triage before scheduling remediation.

Factors to consider:

| Factor | Question |
|---|---|
| **Impact** | If triggered, could it cause data loss, account takeover, outage, or data corruption? |
| **Exploitability** | Along which execution path can an attacker/user trigger it? |
| **Exposure** | Is the entry point public, internal-only, privileged, or unreachable? |
| **Asset criticality** | Does the module handle payments, identity, secrets, PII, or low-sensitivity logic? |
| **Confidence/evidence** | Is the trace feasible, are contracts complete, and was the finding verified? |
| **Reachability** | Is the code deployed/called in production configurations? |
| **Blast radius** | Does one bug affect multiple tenants/modules/transactions? |
| **Compensating controls** | Are validation, authorization, WAF, isolation, or monitoring mitigating it? |
| **Remediation effort** | Single-method edit or multi-API/schema migration? |
| **Regression risk** | Could the change cause downtime or break compatibility? |

### 7.1. Severity Does Not Equal Priority

- **Severity** describes how serious a violation is if the property fails.
- **Confidence** describes how certain the finding or trace is per tool/process.
- **Priority** is an organizational decision on handling order based on risk and context.
- **Effort** is expected fix resources, not danger level.

Do not downgrade a finding's severity merely because it is hard to fix. Preserve raw severity and use priority/target date separately to reflect planning.

### 7.2. Illustrative Risk-Scoring Model

A team may use a 1–5 qualitative scale for factors, for instance:

\[
RiskScore = Impact \times Exploitability \times Exposure \times Confidence
\]

This formula is **solely an illustrative internal heuristic**, not a universal measurement standard. Multiplying by confidence can sharply depress the score of a latent risk; for critical issues, enforce independent **hard gates** instead of letting a low composite score obscure danger.

Another approach uses a classification matrix:

| Impact | Exposure/Exploitability | Suggested Handling Tier |
|---|---|---|
| Very high | Public/reachable, clear exploit path | Critical: urgent fix, escalation |
| High | Reachable via authenticated flow | High: prioritize in next sprint |
| Medium | Internal or requires multiple conditions | Medium: schedule on roadmap with owner |
| Low | Unreachable in production or limited impact | Low: fix when touching nearby code |
| Unknown | Missing context/model/evidence | Investigate: clarify before ranking |

**Do not assign Low merely because the analyzer found no source.** Missing models or missing scope may be a verification gap.

### 7.3. Hard Gates for Mandatory Risk Categories

Certain issue families warrant dedicated policies, such as:

- SQL injection with an untrusted source reaching SQL execution;
- Authentication/authorization bypass;
- Secret exposure or severe credential handling flaws;
- Unsafe deserialization on flows receiving untrusted data;
- Exploitable path traversal or command injection;
- Bugs capable of causing data loss or integrity corruption.

This list must reflect your actual threat model and business context. A hard gate may demand triage even when the finding is **existing**; a baseline is not a shield against fixing a known severe risk.

## 8. Evidence-Based Triage: Verify Before Assigning Fixes

A finding in legacy code must be understood before becoming a ticket.

Suggested triage workflow:

1. Confirm the report belongs to the right commit, module, JDK, classpath, and tool version.
2. Check the rule ID and property description.
3. Open the primary location and related locations.
4. Read the CFG/call trace/source-to-sink path if provided by the tool.
5. Check branch conditions, exceptional edges, and alias/heap effects.
6. Inspect source/sink/sanitizer/contract models.
7. Determine whether the path is reachable in production configs.
8. Classify as confirmed, false positive, model/config issue, or unknown.
9. Record impact, exposure, owner, and plan.
10. When fixing, create regression tests/fixtures to preserve safe behavior.

### 8.1. SQL Taint Example in a Legacy Application

~~~java
void search(Connection connection, String name)
        throws SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
~~~

If `name` originates from an HTTP request, a taint analyzer may report a source-to-sink path. During triage, verify:

- The actual request source;
- Controller/service/repository calls;
- Whether context-appropriate sanitization exists;
- Whether the sink executes dynamic SQL;
- Whether any framework model or wrapper API is missing;
- Whether the endpoint is exposed and what authorization applies.

A common remediation is parameterized queries:

~~~java
void search(Connection connection, String name)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.executeQuery();
    }
}
~~~

Binding separates SQL values from query syntax. If table/column names are dynamic identifiers, placeholders usually cannot replace identifiers; use allowlists and appropriate safe query construction.

### 8.2. Nullness and False-Positive Example

~~~java
String normalize(String input) {
    if (input == null) {
        return "";
    }
    return input.trim();
}

int length(String input) {
    return normalize(input).length();
}
~~~

If the analyzer reports a null dereference in `length`, check:

- Was the right method body/implementation analyzed?
- Are there overrides or different dynamic dispatch targets?
- Was the summary of `normalize` computed accurately?
- Is the analyzer missing library/framework contracts or using a stale cache?
- Is the finding location from stale bytecode output?

Do not suppress immediately before verifying call targets and summaries. If the checker does not understand the method contract, add appropriate models/annotations and re-test.

### 8.3. Resource Leak Example

~~~java
InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
~~~

A method returning a stream to its caller may **transfer ownership** rather than leak a resource. Triage must understand the contract: is the caller responsible for closing, or must the method close it itself? A rule seeing only `open()` without `close()` in the same method may report a potential leak due to limited context. Document ownership and inspect callers before classifying.

## 9. Prioritizing by Module and Business Criticality

Not all modules share the same exposure.

An illustrative classification table:

| Module | Role | Suggested Default Priority | Reason for Verification |
|---|---|---|---|
| Identity/authentication | Login, tokens, authorization | Very high | Account takeover, privilege escalation |
| Payment/billing | Transactions and balances | Very high | Financial integrity, fraud |
| Public API/web | External inputs | High | Broad attack surface |
| Persistence | SQL, data mapping, transactions | High | Injection, corruption, data loss |
| Admin tooling | Operational privileges | High | Privileged actions |
| Internal batch | Scheduled processing | Depends on data sensitivity | Can process huge data volumes |
| Reporting | Read-only reports | Depends on PII/exposure | Data leakage and privacy |
| Test utilities | Test-only | Lower for production risk | Can still affect CI/supply chain |

This table only **guides triage**. A test utility might still hold secrets or run in a privileged pipeline; an internal batch job can have massive impact if processing millions of records.

### 9.1. Ownership Along Code Boundaries

Findings should be assigned to the team capable of fixing the module and understanding its contracts. Use CODEOWNERS, module ownership, or a service ownership registry. If a finding crosses modules, assign a coordinating owner plus boundary owners.

Do not assign one "fix all nullness findings" ticket to a team that does not own the affected modules. Splitting by issue family/module aids execution, while retaining links to **shared root causes** when multiple findings stem from one API contract.

## 10. Partitioning the Backlog into Remediation Groups

Not every finding is an independent task. Many findings can be resolved by a single foundational change:

- Adding nullness contracts to a library wrapper;
- Replacing a shared API with prepared statements;
- Creating resource-management helpers using try-with-resources;
- Standardizing authentication/authorization middleware;
- Upgrading dependencies with security fixes;
- Fixing source/sink models to eliminate false positives;
- Migrating away from an old API with unsafe defaults.

### 10.1. Grouping by Root Cause

| Group | Example | Benefit |
|---|---|---|
| **Rule family** | Nullness, taint, resource | Specialized training and remediation |
| **Shared API/root cause** | Nullable-returning wrapper, unsafe query helper | Fix once, clear many findings |
| **Module/team** | Payment, identity, reporting | Clear ownership and capacity |
| **Attack surface** | Public HTTP, admin endpoints | Exposure-first prioritization |
| **Migration wave** | Java version, dependency upgrade | Aligned with technical roadmap |
| **Confidence/model gap** | Unresolved framework sources | Improve analyzer before editing code |

Grouping must never lose individual finding identities. After remediation, re-scan to know **which exact records disappeared**.

### 10.2. Distinguishing Code Fixes from Analyzer Model Fixes

A finding can disappear because:

- Code was fixed properly;
- The rule was disabled;
- Files were excluded;
- Suppressions were added;
- Analyzer models were updated and proved the reported path was a false positive;
- Scan scope was narrowed.

Only the first case is code remediation. Model updates can be **remediation for false positives**, yet must preserve evidence and run regression tests. The remaining cases alter visibility/observation and must not count as fixed bugs.

## 11. Blocking New Findings on Pull Requests
A common implementation analyzes the full required scope and then **compares current findings against a baseline or merge-base state** to identify new findings. Avoid scanning only diff lines while ignoring interprocedural effects.

### 11.1. Delta Analysis Does Not Mean Diff-Only Scanning

Suppose a PR modifies `Repository.findUser`. A SQL injection finding may sit in another method along the same call chain or in a caller. An analyzer inspecting only diff files may miss this impact without incremental dependency analysis.

Distinguish:

- **Diff-only scan:** feeds only changed files/lines into the analyzer. Fast yet can miss impacts outside the diff.
- **Whole-scope scan + baseline comparison:** analyzes full scope, then classifies new/existing. Slower yet easier to interpret.
- **Incremental dependency-aware scan:** analyzes affected parts per dependency graph; effective if the engine guarantees proper invalidation.
- **Changed-code finding policy:** blocks only findings whose locations/traces touch changed regions. Requires defining relevance, especially for multi-location findings.

A finding with an old primary location whose trace passes through a freshly edited method can still be a **semantically new finding**. If the gate compares primary line alone, it can miss it.

### 11.2. Choosing the Right Baseline for Pull Requests

A PR typically compares against the merge base or target branch. Decide:

- Is the baseline the latest completed scan snapshot of the target branch?
- Was the baseline created on the merge-base commit or a release snapshot?
- If the target branch advances while the PR is open, do you rebase/recompute?
- If rule versions change, does the baseline migrate or trigger a full rescan?
- How are findings caused by dependency/build config changes classified as new?

Do not compare against an arbitrary baseline merely because it is the closest file in the workspace. Record **baseline ID, source commit, analyzer/ruleset versions, and scope**.

### 11.3. Conceptual Gate Logic Example

~~~text
if requiredScan.status != COMPLETE:
    gate = INCOMPLETE
else:
    findings = normalize(allRequiredReports)
    delta = compare(findings, approvedBaseline)
    violations = applyPolicy(delta.newFindings, gatePolicy)

    if violations is not empty:
        gate = FAIL
    else:
        gate = PASS
~~~

This is pseudocode. In real systems, define explicitly at which step suppressions, exceptions, and severity filtering apply. Never let report parse errors, timeouts, or missing modules turn into an empty finding list.

### 11.4. Gates by Change Type

| Change | Suggested Gate |
|---|---|
| Source code in payment module | No new Critical/High security findings |
| Dependency/JDK change | Broader scan and check dependency-related findings |
| Build/analyzer config change | Review scope/rule changes; never auto-baseline new findings |
| Added generated source | Ensure generated output stays inside scan scope |
| Documentation-only edit | May skip compile-dependent scans if policy explicitly defines, yet never bypass required repository checks |
| Source/sink model change | Re-evaluate affected findings and review baseline migration |

Do not create broad exemptions based on filenames or commit messages without an auditable policy.


## 12. Verifying Remediation and Closing Debt Properly

A ticket should not transition to Verified fixed merely because a developer committed a fix or deleted the flagged line.

Workflow:

1. Record the finding fingerprint and baseline reference.
2. Fix the root cause in code/config, or update analyzer models if verified as a false positive.
3. Write appropriate unit/integration/security regression tests.
4. Run the analyzer on the exact commit and the entire affected scope.
5. Confirm the scan is `COMPLETE` and the report matches the right artifact.
6. Verify the finding no longer matches.
7. Check that related findings/callers do not introduce new issues.
8. Update the ticket and baseline lifecycle.
9. Retain evidence: commit, test results, scan ID, and reviewer.

### 12.1. "No Longer Observed" Is Not "Fixed"

A finding may disappear because:

- The module was excluded from scanning;
- The rule was disabled;
- The severity threshold changed;
- The fingerprint changed;
- The scanner failed or timed out;
- A new suppression was added;
- The code was actually fixed.

Only close debt after knowing the cause. `NOT_OBSERVED` is appropriate when unverified; `VERIFIED_FIXED` requires scan/test evidence.

### 12.2. Regression Fixtures Preserve Quality After Remediation

When fixing SQL injection, keep positive/negative fixtures for the source-to-sink path. When fixing resource leaks, keep exceptional-path tests. When fixing nullness, keep direct and interprocedural cases. This helps catch regressions when upgrading analyzers, refactoring, or swapping frameworks.

## 13. Metrics for Tracking Ratchets and Debt Reduction

Do not look at total findings alone. A dashboard can break down:

| Metric | Meaning |
|---|---|
| Current total findings | Observable backlog within scope |
| New findings per PR/release | Newly introduced debt |
| Existing findings | Remaining findings matching the baseline |
| Confirmed true issues | Findings verified as real problems |
| Verified fixed | Findings confirmed fixed by scans/tests |
| False-positive rate | Share of reviewed findings classified as false positives per defined counting rules |
| Accepted risks | Remaining risks with formal approval |
| Expired exceptions | Overdue exceptions awaiting resolution |
| Critical/high aging | Age of high-priority findings |
| Debt by risk band | Backlog distribution by risk tier |
| Scan completeness | Share of runs completing across the mandatory scope |
| Triage lead time | Time from finding appearance to disposition |
| Remediation lead time | Time from confirmation to verified fixed |
| Reopened findings | Findings reappearing after closure |

### 13.1. Measuring Trends Instead of Snapshots

A monthly report should show:

~~~text
Opening confirmed debt: 420
New confirmed issues:   18
Verified fixed:         55
Reclassified false positive: 12
Accepted risks still active: 9
Closing confirmed debt: 383
~~~

This is an example. Do not count `reclassified false positive` as code remediation. Agree on a consistent formula:

\[
ClosingDebt = OpeningDebt + NewConfirmed - VerifiedFixed - ReclassifiedFP
\]

If accepted risks remain real issues, they **stay inside confirmed debt**. Do not subtract accepted risks from total debt merely because an approval is still valid.

### 13.2. Setting Guardrails Against Gaming Metrics

A team can make finding counts drop by:

- Disabling rules;
- Expanding exclusions;
- Adding bulk suppressions;
- Pushing new findings into the baseline;
- Shrinking scan scope;
- Raising severity thresholds;
- Skipping scanners when builds fail.

Therefore, metrics must be paired with **scan scope, tool/ruleset versions, completion status, suppression/exclusion counts, and baseline change audits**. A nicely falling chart with a shrinking scope is not a quality improvement.

## 14. Integrating Policy into IDE, Build, and CI

A legacy strategy is sustainable only when developers receive feedback where they work, while CI enforces shared policy.

### 14.1. IDE and Local Feedback

- Enable low-noise, fast-feedback rules first;
- Show findings at source locations alongside rule IDs and remediation guidance;
- Allow viewing traces or related locations when tooling supports it;
- Use suppressions with clear rationale and narrow scope;
- Never display baseline matches as though the findings were fixed;
- Distinguish local warnings from the final gate across all modules.

IDEs often lack the full CI environment, so "no warnings seen in the open file" does not prove the repository scan is clean.

### 14.2. Gradle/Maven Builds

A Java pipeline can be organized as:

~~~text
generate sources
    -> compile main/test
        -> source checks
        -> compiler-integrated checks
        -> bytecode analysis
            -> normalize reports
                -> baseline comparison
                    -> quality gate
~~~

Task dependencies must match each plugin's actual inputs:

- Source checkers need generated sources if policy covers generated code;
- Compiler checkers run during compilation;
- Bytecode checkers need the corresponding class files/JARs;
- Baseline comparison needs normalized reports;
- Gates need the completion status of every mandatory scanner.

Do not assume all plugins share identical task names or automatically wire into the `check`/`verify` lifecycle. Verify actual plugin versions, task graphs, and output paths.

### 14.3. Pull Request CI and Nightly/Full Scans

| Pipeline | Goal | Required Output |
|---|---|---|
| IDE/local | Early feedback | Fast diagnostics with guidance |
| PR | Block new debt | Delta findings, scan completeness, gate |
| Main branch | Confirm post-merge state | Complete reports and inventory update |
| Nightly/weekly | Broad analysis, debt updates | Full-scope findings, trends, and aging |
| Release | Verify risk before deploy | Policy-compliant full scan and exception review |

If PRs use incremental scans, nightly/full scans can re-verify all modules and dependencies. Nightly results should not automatically alter the PR baseline without a review workflow.

### 14.4. Quality Gate Pseudocode

~~~text
requiredScans = runConfiguredAnalyzers()

if any(requiredScans.status != COMPLETE):
    publishReportsAndDiagnostics()
    return INCOMPLETE

current = normalize(requiredScans.reports)
delta = compareWithApprovedBaseline(current)

newCritical = delta.new where severity == CRITICAL
newHigh = delta.new where severity == HIGH
expiredExceptions = findExpiredExceptions()

if newCritical not empty:
    return FAIL
if policy.blocksNewHigh and newHigh not empty:
    return FAIL
if expiredExceptions not empty:
    return FAIL_OR_REVIEW according to policy

return PASS
~~~

This is pseudocode, not a concrete implementation. In practice, define whether valid exceptions apply per issue family and which hard gates permit no overrides.

## 15. Phased Policy Example

An illustrative configuration may specify:

~~~yaml
quality_policy:
  version: "legacy-ratchet-v1"
  required_scan_status: "COMPLETE"
  baseline:
    id: "legacy-main-baseline"
    update_requires_review: true
  pull_request:
    block_new:
      - severity: "CRITICAL"
        families: ["security", "data-integrity"]
      - severity: "HIGH"
        families: ["security"]
        modules: ["web", "identity", "payment", "persistence"]
    warn_new:
      - severity: "MEDIUM"
        action: "create_or_update_backlog"
      - severity: "LOW"
        action: "report"
  exceptions:
    require_owner: true
    require_approver: true
    require_expiry: true
    max_scope: "finding"
  debt_targets:
    critical: "immediate_triage"
    high: "next_planned_sprint"
    medium: "risk_based_quarterly_plan"
~~~

This is a **policy example**, not a schema for Gradle, Maven, or any scanner. Target timeframes must be agreed on by the organization based on threat models, SLAs, release risk, and capacity.

### 15.1. Avoiding Contradictory Policies

For example, a policy stating both `required_scan_status: COMPLETE` and allowing builds to PASS when SpotBugs is skipped is self-contradictory. Clearly define:

- Which scanners are mandatory for each module;
- When a scanner may be marked `NOT_APPLICABLE`;
- Who approves scope changes;
- Whether analyzer infrastructure failures yield `FAIL` or `INCOMPLETE`;
- When retries are permitted;
- Which issue families cannot be overridden.

## 16. 30/60/90-Day Plan (Reference Template)

| Phase | Key Activities | Completion Evidence |
|---|---|---|
| **Days 0–30** | Inventory, scope verification, baseline, critical triage, report-only PRs | Reviewed baseline, owner map, scan manifest |
| **Days 31–60** | Block new criticals, high-risk remediation, time-bounded exceptions | Active PR gates, tickets with owners/deadlines |
| **Days 61–90** | Expand high-risk rules, reduce systemic causes, cross-check full scans | Shrinking debt trend, tracked completeness |
| **Beyond 90 days** | Expand policy by issue family, trim exceptions, upgrade rulesets | Stable ratchet, periodically updated roadmap |

This is only a reference cadence. A large system or one with many critical findings may take longer; a small project with solid tooling may move faster. Do not treat timelines as KPIs before defining scope and team capacity.


A common implementation analyzes the full required scope and then **compares current findings against a baseline or merge-base state** to identify new findings. Avoid scanning only diff lines while ignoring interprocedural effects.

### 11.1. Delta Analysis Does Not Mean Diff-Only Scanning

Suppose a PR modifies `Repository.findUser`. A SQL injection finding may sit in another method along the same call chain or in a caller. An analyzer inspecting only diff files may miss this impact without incremental dependency analysis.

Distinguish:

- **Diff-only scan:** feeds only changed files/lines into the analyzer. Fast yet can miss impacts outside the diff.
- **Whole-scope scan + baseline comparison:** analyzes full scope, then classifies new/existing. Slower yet easier to interpret.
- **Incremental dependency-aware scan:** analyzes affected parts per dependency graph; effective if the engine guarantees proper invalidation.
- **Changed-code finding policy:** blocks only findings whose locations/traces touch changed regions. Requires defining relevance, especially for multi-location findings.

A finding with an old primary location whose trace passes through a freshly edited method can still be a **semantically new finding**. If the gate compares primary line alone, it can miss it.

### 11.2. Choosing the Right Baseline for Pull Requests

A PR typically compares against the merge base or target branch. Decide:

- Is the baseline the latest completed scan snapshot of the target branch?
- Was the baseline created on the merge-base commit or a release snapshot?
- If the target branch advances while the PR is open, do you rebase/recompute?
- If rule versions change, does the baseline migrate or trigger a full rescan?
- How are findings caused by dependency/build config changes classified as new?

Do not compare against an arbitrary baseline merely because it is the closest file in the workspace. Record **baseline ID, source commit, analyzer/ruleset versions, and scope**.

### 11.3. Conceptual Gate Logic Example

~~~text
if requiredScan.status != COMPLETE:
    gate = INCOMPLETE
else:
    findings = normalize(allRequiredReports)
    delta = compare(findings, approvedBaseline)
    violations = applyPolicy(delta.newFindings, gatePolicy)

    if violations is not empty:
        gate = FAIL
    else:
        gate = PASS
~~~

This is pseudocode. In real systems, define explicitly at which step suppressions, exceptions, and severity filtering apply. Never let report parse errors, timeouts, or missing modules turn into an empty finding list.

### 11.4. Gates by Change Type

| Change | Suggested Gate |
|---|---|
| Source code in payment module | No new Critical/High security findings |
| Dependency/JDK change | Broader scan and check dependency-related findings |
| Build/analyzer config change | Review scope/rule changes; never auto-baseline new findings |
| Added generated source | Ensure generated output stays inside scan scope |
| Documentation-only edit | May skip compile-dependent scans if policy explicitly defines, yet never bypass required repository checks |
| Source/sink model change | Re-evaluate affected findings and review baseline migration |

Do not create broad exemptions based on filenames or commit messages without an auditable policy.

## 17. Risk-Based Debt Reduction Roadmap

Once the baseline and gate are running, you need an executable roadmap. An illustrative plan:

~~~text
Wave 0 — Establish trust
  - Verify scan scope and tool configuration
  - Triage critical findings and obvious false positives
  - Create reviewed baseline and ownership map

Wave 1 — Protect new changes
  - Block new Critical security findings
  - Require scan completeness
  - Add PR feedback and exception process

Wave 2 — Address exposed high-risk debt
  - Public API, identity, payment, persistence
  - SQL injection, auth bypass, unsafe deserialization
  - Assign owners and due dates

Wave 3 — Reduce systemic causes
  - Shared unsafe APIs and library contracts
  - Resource lifecycle patterns
  - Dependency and framework migrations

Wave 4 — Expand quality ratchet
  - Block new High/Medium findings by family
  - Increase module coverage
  - Reduce exceptions and suppression scope

Wave 5 — Continuous improvement
  - Retire fixed baseline entries
  - Review risk acceptances and expired exceptions
  - Tune rules and measure trend
~~~

The roadmap must adapt to threat models, release calendars, team capacity, and analyzer stability. Do not promise a fixed percentage of findings cleared without knowing effort and dependencies.

### 17.1. Allocating by Sprint and Capacity

A sprint may reserve a fixed portion of capacity for quality debt, for example:

- One group fixes critical/high security findings;
- One group addresses shared root causes;
- Module teams clear medium findings when touching nearby code;
- Someone maintains analyzer models/false-positive triage;
- CI owners ensure reports and gates stay reliable.

Capacity ratios are management decisions with no universal number fitting every project. If the backlog does not shrink even as the team keeps "closing tickets," check whether findings were closed via remediation or merely via suppression/exclusion/baseline edits.

### 17.2. Prioritizing High-Leverage Root Causes

For example, 40 SQL injection findings may originate from one legacy helper concatenating SQL strings. Fixing the helper or properly migrating the API can eliminate many findings and prevent new bugs. A cluster of 60 nullness warnings may stem from one wrapper returning nullable without a contract.

Prioritizing root causes shrinks debt faster than line-by-line edits, yet requires:

- Verifying all callers;
- Assessing backward compatibility;
- Writing behavioral tests;
- Migrating module by module if the API is widely used;
- Re-scanning the entire affected scope;
- Keeping the list of linked findings to verify coverage.

## 18. Case Study: Applying a Ratchet to a Multi-Module Java Application

Suppose an e-commerce system has these modules:

~~~text
identity/
web-api/
catalog/
checkout/
payment/
persistence/
batch/
reporting/
~~~

The first scan on a locked commit yields illustrative results:

| Group | Critical | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| Security/data flow | 4 | 38 | 72 | 20 | 134 |
| Nullness/API misuse | 1 | 22 | 180 | 250 | 453 |
| Resource lifecycle | 0 | 12 | 68 | 94 | 174 |
| Code quality/style | 0 | 0 | 240 | 1,100 | 1,340 |
| **Total** | **5** | **72** | **560** | **1,464** | **2,101** |

Figures are illustrative only. Scans must complete and scope must be recorded before creating a baseline.

### 18.1. First Step: Verify Critical Findings

The team does not immediately block on all 2,101 findings. They prioritize:

1. Verifying the 5 Criticals;
2. Triaging the 72 Highs;
3. Inspecting paths from public API/identity/payment to databases;
4. Identifying findings caused by missing framework models;
5. Separating evidence-backed false positives from uninvestigated findings.

If 2 of the 4 security findings have real HTTP-to-SQL paths in `payment`, they are handled urgently. If a resource leak finding is an ownership transfer with a clear contract and callers closing along all paths, it can be classified false positive after review and a regression fixture.

### 18.2. Step Two: Build a Reviewed Baseline

The baseline is built from a fixed commit with:

- 8 modules in scope;
- Main source sets and bytecode outputs;
- Pinned JDK/dependency lockfile;
- Analyzer/ruleset versions;
- Generated sources policy;
- Reviewed exclusions;
- Report digest and `COMPLETE` scan status.

Verified findings do not turn into risk acceptances automatically. The baseline only records that they existed at this milestone.

### 18.3. Step Three: Enable Risk-Based Gates

In the initial phase:

- Block new Critical security/data-integrity findings across all production modules;
- Block new High security findings in `identity`, `web-api`, `checkout`, `payment`, and `persistence`;
- Require complete scans on mandatory modules;
- New Medium findings create owned backlog items;
- New Low findings are reported and tracked by issue family;
- Every exception requires owner, approver, evidence, and expiry.

The team does not block all style findings immediately if the ruleset is not yet stable; they start report-only, tame noise, and later expand the ratchet.

### 18.4. Step Four: Fix Root Causes

Review reveals:

- Many SQL findings come from one legacy query helper;
- Many nullness warnings come from one adapter API lacking contracts;
- Resource findings concentrate in one import pipeline;
- Style findings are widespread yet can be auto-fixed in batches.

Roadmap:

| Wave | Item | Completion Criteria |
|---|---|---|
| 1 | Replace query helper with parameter binding | Regression tests and full-scope scan show no affected SQL findings |
| 2 | Add nullness contracts and fix callers | Caller summaries updated, false-positive fixtures pass |
| 3 | Standardize resource ownership | Exceptional-path tests and scans confirm |
| 4 | Auto-format/lint by module | Ruleset stabilized, new style findings gated |
| 5 | Address Medium/Low by ownership | Backlog aging drops, exceptions reviewed |

### 18.5. Step Five: Measure Outcomes Properly

After one cycle, a report might show:

~~~text
Baseline findings:               2,101
New confirmed findings:             24
Verified fixed:                    310
Reclassified false positives:       45
Accepted risks still active:         7
Current confirmed debt:           1,770
Required scans complete:          100%
New Critical findings:                0
New High security findings:           0
~~~

These are hypothetical figures. `Reclassified false positives` are not 45 fixed bugs; `Accepted risks` remain residual risk. More importantly, scan scope and rulesets must not have shrunk to create an artificial downward trend.

## 19. Operational Roles and Responsibilities

A ratchet cannot belong solely to the scanner administrator. Assign roles clearly:

| Role | Responsibility |
|---|---|
| **Engineering lead** | Approves policy, capacity, and hard gates |
| **Security/AppSec** | Defines threat models, reviews critical/high, source/sink models |
| **Module owner** | Triages and remediates backlog within module |
| **Analyzer maintainer** | Tool versions, rulesets, models, false-positive tuning |
| **CI/build owner** | Task wiring, scan completeness, report publishing, gate behavior |
| **Risk approver** | Authorizes residual risk within scope and expiry |
| **Developer/PR author** | Fixes new findings, supplies context and tests |

### 19.1. Escalation Rules

An escalation workflow should specify:

- Critical finding with a clear exploit path: notify security owner and module owner immediately;
- High finding on public/auth/payment paths: short triage deadline per internal SLA;
- Incomplete scan on required scope: gate must never report PASS;
- Exception nearing expiration: notify owner/approver and plan remediation;
- Large baseline change or rule disable: requires independent review;
- Finding reappearing after `Verified fixed`: reopen ticket and investigate regression.

Exact SLAs must be set by the organization based on risk level, regulatory/customer obligations, and operational capacity. No single timeline fits every product.

### 19.2. Baseline and Ruleset Change Policy

Baselines/rulesets are part of quality control, so edits need review:

- Who is authorized to update the baseline?
- Is justification required for every newly added finding?
- Who approves disabling/excluding a rule?
- Are diffs saved between before/after baselines?
- Is a full scan run when changing analyzer versions?
- Are there test fixtures verifying rule behavior?
- Can changes be rolled back if a gate proves noisy or misses bugs?

Do not let the person fixing a finding approve baselining that very finding when policy requires separation of duties.

## 20. Managing Time-Bounded Exceptions



Not every new finding can be fixed immediately within a PR. Exceptions, however, must be narrow, transparent, and time-bounded.

An illustrative exception record:

~~~yaml
exception:
  id: "EX-2026-0042"
  finding_fingerprint: "<finding-id>"
  rule_id: "POSSIBLE_RESOURCE_LEAK"
  scope:
    module: "legacy-import"
    symbol: "Importer.openLegacyStream"
  reason: "Ownership is transferred to caller under documented API contract"
  evidence: "Caller closes stream in all supported paths"
  owner: "import-platform-team"
  approver: "engineering-security-owner"
  compensating_controls:
    - "Caller lifecycle regression test"
  created_at: "<date>"
  expires_at: "<date>"
  review_trigger:
    - "API ownership contract changes"
    - "Module migration completes"
~~~

This is an illustrative example, not a universal schema. For real high-severity findings, exceptions require properly authorized approval and risk controls.

### 20.1. Exceptions Must Have Narrow Scope

Order of preference:

1. Specific finding fingerprint;
2. Specific method/symbol;
3. Specific file if no finer identity exists;
4. Module/rule scope only with clear rationale and expiry.

Avoid suppressing an entire package/module for a single finding. The wider the scope, the easier it hides unrelated new findings.

### 20.2. Expiration Must Have Deterministic Behavior

When an exception expires:

- The finding returns to the policy gate;
- The owner is notified before the deadline;
- Renewal is permitted only after review and updated evidence;
- Never extend indefinitely simply because a ticket is unfinished.

If the platform lacks automatic expiry, add a scheduled job/report checking expirations with an accountable owner.

### 20.3. Risk Acceptance Must Not Bypass Hard Gates

A valid risk acceptance is an authorized decision regarding **residual risk**, not a trick to make a finding disappear from reports. For Critical issues, policy may disallow exceptions under specific conditions; this must be defined by organizational threat models and governance.
## 21. Anti-Patterns When Adopting Static Analysis in Legacy Projects

The following practices commonly defeat ratchets or create a false sense of security:

1. **Enabling all rules and blocking immediately:** massive backlogs fail every PR; teams tend to shut off the tool instead of iterating on a roadmap.
2. **Baselining all findings without triage:** severe new findings get treated as existing or legitimized unreviewed.
3. **Diff-only scanning:** misses interprocedural impacts and dependency changes that break other callers.
4. **Treating vanished findings as fixed:** may result from exclusions, suppressions, changed fingerprints, or incomplete scans.
5. **Using severity as the sole priority:** ignores exposure, asset criticality, and exploitability.
6. **Broad suppressions:** one package-level annotation/exclusion can hide unrelated new findings.
7. **Unexpiring exceptions:** temporary risk acceptance becomes permanent.
8. **No owner:** the backlog exists with nobody accountable.
9. **No full-scope verification:** incremental scans missing invalidation can miss bugs.
10. **Counting false positives as remediation:** dashboards shrink while code stays unchanged.
11. **Disabling rules to cut noise:** metrics look nicer while coverage drops.
12. **Allowing gates to PASS when scanners skip:** missing results are mistaken for clean scans.
13. **Not keeping raw reports:** hinders investigating baseline matching or rule upgrades.
14. **Not reviewing baseline changes:** PRs can slip new findings into the baseline to dodge gates.
15. **Equating risk acceptance with bug fixes:** governance decisions do not eliminate technical causes.

### 21.1. Signals That a Ratchet Is Being Gamed

- New findings approach 0 while exclusions/suppressions spike;
- Total debt drops right when scan scope shrinks;
- Critical findings shift to Low with no evidence of code changes;
- Baselines are updated frequently without reviewers;
- Complete scan rate drops or reports go missing;
- Tickets close rapidly without commit/test/scan evidence;
- Expired exceptions are repeatedly renewed without remediation plans.

When spotting these signals, review **configuration and governance** before concluding the codebase improved.

## 22. Practice Exercises

### Exercise 1 — Baseline or Remediation?

A SQL injection finding sits in the baseline. A new PR does not edit that method and CI marks it `existing`.

**Question:** Has the finding been remediated? What should the backlog and gate reflect?

### Exercise 2 — New Critical in Legacy Code

A PR edits only UI code, yet a full scan discovers a new Critical SQL injection in `persistence` due to a change in a shared helper.

**Question:** Can merging be allowed because the finding is outside UI files? Which impact path must be checked?

### Exercise 3 — Incomplete Scan

SpotBugs is skipped because compilation failed, while the source scanner completes and reports 0 findings.

**Question:** Should the overall gate be PASS, FAIL, or INCOMPLETE? Why?

### Exercise 4 — Severity and Priority

A High finding sits in undeployed test code; a Medium finding sits in a public API handling PII with a trustworthy trace.

**Question:** Which finding might be prioritized first? What information still needs verification?

### Exercise 5 — False Positive Due to Ownership

A method opens an `InputStream` and returns it to its caller. The caller closes the stream on all paths per API contract.

**Question:** Before suppressing resource leak, what evidence is required? Which backlog status fits?

### Exercise 6 — Overly Broad Exception

A team suppresses the entire `RESOURCE_LEAK` rule across the `import` package to handle a single finding.

**Question:** What is the risk of this scope? What is the alternative?

### Exercise 7 — Unreviewed Baseline Update

A PR adds 15 new fingerprints to the baseline with no tickets or approvals.

**Question:** Why does this break the ratchet? What process is required?

### Exercise 8 — Shared Root Cause

There are 35 SQL injection findings caused by one string-concatenating SQL helper used across multiple modules.

**Question:** Should 35 independent tasks be created or one high-leverage remediation? How should callers be checked?

### Exercise 9 — Changed-Code Gate

A finding's primary location sits in an old method, yet its trace passes through a callee edited in the PR.

**Question:** What can happen if the gate compares only lines in the diff? How should identity/traces be handled?

### Exercise 10 — Vanishing Findings

After a PR, 100 findings disappear. At the same time, a module was excluded from scanning.

**Question:** Can those 100 findings count as verified fixed? What must the report state?

### Exercise 11 — Expired Risk Acceptance

A SQL injection was temporarily approved. The expiry date has passed and the code remains unfixed.

**Question:** Does a baseline match let the gate keep PASSing? What action is required?

### Exercise 12 — Shrinking Backlog via False-Positive Reclassification

A review confirms 20 findings are false positives due to missing framework models. Code is unchanged, models are added, and regression fixtures prove the reported paths infeasible.

**Question:** Can confirmed issue debt be reduced? Which metrics/evidence must be retained?

### Exercise 13 — Per-Module Ratchet

`identity` and `payment` carry high risk; `reporting` has lower exposure yet contains PII.

**Question:** Should the exact same gates/severity thresholds apply to all modules? Propose a tiered policy.

### Exercise 14 — Upgrading Analyzer Version

After upgrading the tool, findings jump 40% despite unchanged source.

**Question:** Which factors must be checked before creating a new baseline or blocking merges?

### Exercise 15 — Closing Tickets

A developer fixes a null dereference and unit tests pass. The analyzer shows zero findings, yet the scan ran only a different module.

**Question:** Can it transition to `Verified fixed`? Which scan is required?

### Exercise 16 — Debt Metric

Start of month has 500 confirmed issues. That month brings 30 new confirmed, 70 verified fixed, 10 reclassified false positives, and 5 remaining accepted risks.

**Question:** What is closing confirmed debt if accepted risks remain real issues? Do you subtract the 5 accepted risks?

### Exercise 17 — Choosing Hard Gates

A project wants to block new Critical/High. Yet the tool completed only source scanning; bytecode scanning has not run on `payment`.

**Question:** Can policy be considered fully enforced? What status is needed?

### Exercise 18 — Building a Roadmap

A legacy module has 400 Medium findings, many concentrated in one API wrapper. The team has limited capacity.

**Question:** Where to start to cut debt effectively while still avoiding new debt?

## 23. Suggested Solutions

**Exercise 1.** No. The finding still exists; record `existing` in the gate while keeping it in confirmed debt backlog with owner/priority. Mark verified fixed only after fixing and scan confirmation.

**Exercise 2.** Do not auto-allow merging. Inspect the shared helper/callers, data-flow path from untrusted source to SQL sink, and hard-gate policy. New Critical findings must follow policy even when primary location is outside UI.

**Exercise 3.** INCOMPLETE. Mandatory bytecode scan did not run; 0 source findings do not prove bytecode scope is clean.

**Exercise 4.** You may prioritize the public API Medium due to exposure and PII; still verify reachability, impact, authentication, data sensitivity, and confidence. Do not arbitrarily downgrade High in test code if it can be packaged/run in pipelines.

**Exercise 5.** Require the API ownership contract, call sites, stream closure on all normal/exceptional paths, tests, and matching source/artifacts. After review, record False positive or model/config correction, not Fixed.

**Exercise 6.** Can mask many real leaks in the package. Suppress by specific fingerprint/method or fix ownership/`try-with-resources`; exceptions require rationale and expiry.

**Exercise 7.** New findings become legitimized as existing, stripping the gate's ability to block new debt. Require baseline diffs, tickets, rationale, owner, reviewers, and approvals; hard-gate issues cannot be auto-added.

**Exercise 8.** Prioritize the helper root cause, verify all callers/overloads, replace with parameterized queries or safe APIs, add tests, and scan all affected modules. Keep links per finding for confirmation.

**Exercise 9.** New findings may be missed because the primary location is old. Gates should examine related locations/traces and dependency-aware impact, not just line diffs.

**Exercise 10.** No. Excluding the module altered scope. Record findings as not observed due to scope change, not verified fixed; re-run with the module in scope to verify.

**Exercise 11.** No. Expired approvals must return to the gate or escalate per policy. The owner must remediate or request a new renewal with evidence/approver.

**Exercise 12.** Confirmed issue debt can be reduced once review confirms false positives. Retain raw findings, model version, reviewer decisions, regression fixtures, and scan evidence; do not count as code remediation.

**Exercise 13.** Tiering is appropriate. `identity`/`payment` need strict hard gates for security/data integrity; `reporting` must still guard PII exposure. Base policy on assets/exposure, not module names alone.

**Exercise 14.** Check default rules, ruleset digests, severity mappings, scan scope, classpath, generated code, tool bug fixes, report schemas, suppression/baseline matching, and execution completeness. Run corpus/golden fixtures before updating baselines.

**Exercise 15.** Not yet. Require a completed scan on the module holding the method, exact commit/artifact, same ruleset, and affected callers. Passing unit tests are supplementary evidence, not a substitute for static-analysis verification.

**Exercise 16.** Closing debt = 500 + 30 - 70 - 10 = 450. Do not subtract the 5 accepted risks because they remain active confirmed issues.

**Exercise 17.** No. Required bytecode scan is incomplete. Gate must be INCOMPLETE/blocked per policy; finish the scan or formally approve a scope change.

**Exercise 18.** First verify the 400 findings and find the wrapper root cause. Fix the API cleanly in narrow scope, migrate callers in waves, write regression tests, maintain the new-finding gate, and scan affected modules. Prioritize high-exposure/high-impact callers first.
## 24. Legacy Project Operational Checklist

Before bringing a ratchet into the main branch, confirm:

1. **Baseline:** are source commit, JDK, dependencies, tool/ruleset versions, and scope pinned?
2. **Completeness:** was the baseline built from a `COMPLETE` scan across all mandatory modules?
3. **Inventory:** do findings have rules, locations, evidence, statuses, owners, and priorities?
4. **Risk:** are critical/high issues triaged by exposure, impact, and exploitability?
5. **Ground truth:** are false positives reviewed rather than suppressed by gut feel?
6. **New-finding gate:** are baseline references and changed-code semantics defined?
7. **Dependency awareness:** do scans account for callers/callees, generated code, and module dependencies?
8. **Hard gates:** do mandatory issue families have dedicated policies?
9. **Exceptions:** do they have narrow scope, rationale, owner, approver, expiry, and compensating controls?
10. **Remediation:** are tickets closed only after regression tests and right-scope scans?
11. **CI behavior:** are missing/timed-out/parse-failed scans prevented from appearing as zero findings?
12. **Metrics:** are new/existing/fixed/FP/accepted/expired and completeness reported separately?
13. **Governance:** are baseline/ruleset/exclusion changes reviewed and audited?
14. **Roadmap:** is the backlog partitioned by root cause, risk band, module, and capacity?
15. **Review cadence:** are full scans, analyzer upgrades, and policy tightening scheduled clearly?

## 25. Summary

- Legacy projects need to **block new debt and reduce old debt in parallel**; do not block on all findings on the first scan when the backlog is huge and rulesets are unverified.
- **Baselines** record debt at a milestone; **new-finding gates** control changes; **suppressions** hide findings; **risk acceptances** authorize residual risk; only **verified remediation** counts as fixed bugs.
- Ratchets must rest on scans of the **right commit, right scope, and `COMPLETE` status**. Partial scans, missing reports, or stale artifacts must never turn into PASS.
- Prioritize the backlog by **impact, exploitability, exposure, asset criticality, confidence, reachability, and remediation effort**, while keeping hard gates for mandatory risks.
- Triage must read rules, source/sink traces, CFGs/call graphs, ownership contracts, and framework models before concluding false positive.
- Grouping backlog by **root cause** helps fix many findings at once; still retain individual finding identities to confirm remediation.
- Exceptions and risk acceptances need **owners, approvers, evidence, scope, and expiry**; baselines are not indefinite approvals.
- PR gates must account for interprocedural effects; diff-only scans can miss findings whose primary location sits outside edited regions.
- Measure **new findings, verified fixed, confirmed debt, false positives, accepted risks, expired exceptions, and scan completeness**; never let exclusions/suppressions beautify numbers.
- Wave/sprint plans require capacity, ownership, regression tests, full-scope verification, and a schedule to tighten policies.
- A sustainable ratchet both protects new changes and helps the team pay down technical debt by risk while keeping product delivery moving.

**Key question:** "Is the new change introducing additional risk into the system, and among the remaining legacy issues, which one must be fixed first based on evidence, exposure, and real impact?"







