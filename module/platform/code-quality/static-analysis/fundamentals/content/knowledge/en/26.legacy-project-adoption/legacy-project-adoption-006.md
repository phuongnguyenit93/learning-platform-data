# Assigning Ownership, Fixing Configurations, and Approving Exceptions

When introducing static analysis into a long-lived Java project, the initial run can produce hundreds or thousands of alerts. Some are real bugs that have existed for years; some are convention violations; some are false positives because the analyzer does not yet understand a framework or internal contract; others appear because the build supplies only a partial classpath. If you enable a strict quality gate across the entire repository immediately, many pull requests may fail due to old debt. If you turn off rules or suppress in bulk to keep CI green, the team loses visibility into new bugs.

For sustainable adoption, a legacy project needs to define **who owns a finding**, **who has authority to modify configurations**, **who approves exceptions**, and **what conditions mark an alert as resolved**. This is both a technical and operational matter: analyzers generate evidence; teams are accountable for code; platform/build owners maintain pipeline quality; security or architecture owners decide risks within their domains.

This lesson belongs to the **Legacy Project Adoption** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The focus is on organizing ownership, managing legacy backlogs, fixing analyzer configurations, and exception-approval workflows across Java builds, IDEs, and CI.

> **Principle:** Every finding must have a clear path to an accountable owner and a meaningful status. Exceptions require scope, rationale, an approver, and a review milestone. Configuration edits altering analysis scope must be reviewed as changes affecting quality and security.

## Learning Objectives

After this lesson, you will be able to:

1. Divide responsibilities among developers, module owners, build/platform owners, security reviewers, and exception approvers.
2. Design a finding lifecycle from detection, triage, assignment, remediation, and verification to closure.
3. Distinguish new findings, legacy technical debt, false positives, accepted risks, duplicates, and results lacking sufficient evidence.
4. Establish a baseline for a legacy repository without losing the ability to detect new violations.
5. Modify source set, classpath, ruleset, suppression, and task configurations in Maven/Gradle under control.
6. Set SLAs and prioritization rules based on risk, blast radius, and exploitability.
7. Design waivers with owner, justification, evidence, expiry, and revocation conditions.
8. Organize quality gates by adoption stage and module ownership.
9. Review configuration changes to catch accidental module exclusions, rule disables, or baseline inflation.
10. Build review, escalation, and debt-burn-down measurement processes without incentivizing hiding findings.

## 1. Why Do Legacy Projects Need a Clear Ownership Model?

A long-lived repository may contain multiple modules maintained by different teams, untested code, old dependencies and build plugins, generated sources, framework magic, reflection, annotation processors, and rules never previously enabled. Informally accepted findings may be scattered across source suppressions, XML exclusions, or old review notes.

Without ownership:

- Findings bounce across teams with nobody claiming them.
- Developers self-suppress just to finish a task.
- The platform team disables rules to avoid red builds.
- Security reviewers do not know which exceptions were approved.
- Findings vanish after refactoring without clarity on whether they were fixed or excluded.
- The backlog grows with no remediation priority.

An analyzer can point out locations and violation hypotheses. It does not know who has authority to alter business logic, who owns a public API, or who bears the risk of a production endpoint. **Ownership must be designed alongside the pipeline**, not bolted on after a dashboard fills with thousands of alerts.

## 2. Five Roles and Decision Boundaries

| Role | Primary Responsibility | Decisions Authorized |
|---|---|---|
| **Developer/author** | Understand code, fix findings in their changes, add tests | Implement fixes, propose classifications |
| **Module owner** | Accountable for module quality and backlog | Assign findings, prioritize fixes, confirm contracts |
| **Build/platform owner** | Maintain plugins, rulesets, classpath, tasks, and reports | Update pipeline/config under review workflow |
| **Security/architecture reviewer** | Evaluate findings within domain risk | Verify threats, contracts, architecture, and mitigations |
| **Exception approver/risk owner** | Accept residual risk within delegated authority | Approve waivers, durations, and revocation conditions |

One person may wear several hats on a small team, yet **decision authority must be clear**. The person fixing code should not self-approve exceptions for high-impact security vulnerabilities without independent review.

### 2.1. Module Owner Does Not Mean Fixing Every Line Personally

Module owners are accountable for **ensuring findings have an owner and are closed properly**, not necessarily writing every fix themselves. They may delegate to code owners, API-owning groups, or dependency maintainers.

### 2.2. Platform Owner Does Not Unilaterally Decide Product Risk

Platform owners can tune memory, task wiring, report formats, or fix plugin bugs. Yet disabling security rules, excluding production packages, or altering severity gates changes product risk. Those changes require **policy/risk owners** in the review.

## 3. RACI Responsibility Matrix

RACI clarifies who executes (**R**esponsible), who holds final accountability (**A**ccountable), who is consulted (**C**onsulted), and who is informed (**I**nformed).

| Activity | Developer | Module Owner | Platform Owner | Security Reviewer | Risk Approver |
|---|---|---|---|---|---|
| Verify finding in code | R | A | I | C as needed | I |
| Fix bug and tests | R | A | I | C by risk | I |
| Edit ruleset/build tasks | C | C | R/A | C | I |
| Assess taint/auth findings | R | A | C | R | C |
| Approve security waiver | C | R | I | C/R | A |
| Approve internal style waiver | R | A | C | I | I |
| Change repo-wide scan scope | C | C | R | C | A per policy |
| Verify CI completeness | I | C | R/A | C | I |
| Revoke expired exceptions | R | A | C | C | A per policy |

This is an **organizational template**, not a mandatory RACI standard. Organizations must pick a single clear Accountable party per decision so two groups do not assume the other is responsible.

## 4. Classifying Findings Before Assigning Work

Do not dump every finding into a single backlog with the same status.

| Status | Meaning | Next Action |
|---|---|---|
| **New** | Untriaged new finding | Assign module owner |
| **Confirmed bug** | Evidence of violation exists | Create fix and test work |
| **False positive** | Rule reported wrongly per verified contract/path | Record evidence; propose narrow suppression or rule fix |
| **Accepted risk** | Risk persists or is uneliminated yet temporarily approved | Waiver with owner/expiry/mitigation |
| **Duplicate** | Same logical defect already has a parent finding | Link to primary finding |
| **Needs investigation** | Insufficient evidence | Assign investigator and deadline |
| **Fixed, pending verification** | Fix implemented, awaiting re-run | Run tests/analyzer |
| **Resolved** | Verified violating condition is gone | Close finding |
| **Won't fix** | Decision made not to fix | Rationale and approval per policy |
| **Incomplete analysis** | Module/rule failed to finish analyzing | Fix configuration or re-run |

**False positive and accepted risk are not the same.** False positive means the condition claimed by the rule does not occur within the proven scope. Accepted risk means the risk still exists or is not eliminated, yet an authorized person accepts it.

### 4.1. Do Not Use a Generic "Ignored" Status

If a finding is hidden in a dashboard, readers need to know whether it is hidden because it is a duplicate, verified false positive, active waiver, legacy-debt baseline, disabled rule, out-of-scope file, or incomplete scan. One generic status discards context and hinders auditing.

## 5. Lifecycle of a Finding

```text
Analyzer detects
       |
       v
Attach rule + location + run provenance
       |
       v
Triage by module owner
       |
       +---- Duplicate? ---- Yes ----> Link to root finding
       |
       v
Sufficient evidence?
   /             \
  No             Yes
  |               |
Investigation  Real violation?
                 /       \
               Yes        No
                |          |
            Confirmed   False positive
                |          |
          Create fix    Evidence + rule fix/
                |       narrow suppression
                v
            Implement
                |
         Test + rerun scan
                |
         Verify condition
                |
             Resolved
```

If unable to fix within the deadline, a finding may transition to **accepted risk** via the waiver workflow. Never transition directly to `Resolved` merely to shrink the backlog.

### 5.1. Conditions to Close a Finding

A finding should only be closed with one of the following evidences:

- Code was fixed and analyzer/tests confirm the property is no longer violated.
- Finding was determined to be a false positive with reviewable reasoning.
- Finding was merged as a duplicate into a tracked root issue.
- Rule/config was fixed and re-run proved the earlier result stemmed from a rule or input bug.
- Policy allows waivers to close into a dedicated status with expiry and owner.

If a module was skipped or a rule timed out, the finding has no fresh conclusion; never auto-mark it resolved.

## 6. Establishing Ownership by Module and Code Path

For a multi-module repository:

```text
shop/
  api/
  gateway/
  billing/
  identity/
  persistence/
  shared/
```

You can create an ownership table:

| Module | Primary Owner | Additional Reviewer | Special Risk Area |
|---|---|---|---|
| `api` | API team | Architecture | Public contracts, validation |
| `gateway` | Edge team | Security | External input, authentication |
| `billing` | Finance platform | Security | Money, transactions, precision |
| `identity` | Identity team | Security | Authorization, credentials |
| `persistence` | Data team | Security | SQL, resources, transactions |
| `shared` | Platform team | Architecture | Shared APIs, wide blast radius |

Team names are examples only. Findings can be routed by **module/path ownership** and current code owners.

### 6.1. Cross-Module Findings Need a Coordinating Owner

A taint path has its source in `gateway` and sink in `persistence`. Creating two separate issues without a coordinating owner lets each team assume the other must fix it.

Designate:

- **Primary owner:** accountable for closing the logical finding.
- **Contributing owners:** fix or supply contracts in related modules.
- **Security reviewer:** verifies sources/sinks and mitigations.
- **Evidence link:** trace or reproducer connecting the modules.

A cross-module finding still needs **one person ultimately accountable** for follow-through.

## 7. Prioritizing Backlog by Risk, Not Just Tool Priority

Analyzer priority is a signal defined by the rule. It does not by itself represent impact, exploitability, or business exposure.

An internal priority matrix can weigh impact, exploitability/reachability, exposure, confidence, scope, and mitigations.

| Level | Illustrative Scenario | Action |
|---|---|---|
| **P0 / Critical** | Reachable SQL injection on public endpoint, authorization bypass | Escalate per incident/security process |
| **P1 / High** | Resource/data integrity or auth bug with significant impact | Assign owner and short deadline |
| **P2 / Medium** | Nullness/exception capable of affecting critical functionality | Plan fix in sprint |
| **P3 / Low** | Maintainability, style, or dead code with minor runtime impact | Address on improvement schedule |
| **Unknown** | Missing call target, source model, or evidence | Assign investigation; never auto-downgrade to Low |

Specific tiers and deadlines must fit organizational policy. These are examples for process design, not replacements for existing severity taxonomies or incident response.

### 7.1. Separating Impact from Confidence

A high-impact finding with low confidence still demands early investigation. Keep two dimensions: **risk/impact** is the consequence if the hypothesis holds; **evidence/confidence** is how strongly the hypothesis is supported. This helps prioritize verifying high-consequence warnings that lack complete proof.

## 8. Setting SLAs for Triage and Remediation

SLAs can define maximum time to respond and classify, time to form a fix plan, and time to complete or request a waiver. Avoid collapsing everything into "fix in N days," since complex bugs may need design work or migrations.

Illustrative policy example:

| Level | Initial Triage | Plan/Mitigation | Resolution Milestone |
|---|---:|---:|---|
| Critical | Within business day or per incident policy | Upon confirmation | Per security incident process |
| High | 1 business day | 2 business days | Current sprint or approved deadline |
| Medium | 3 business days | Sprint planning | Per team plan |
| Low | 1 week | Backlog grooming | As capacity permits |
| Unknown, high impact | 1 day | Gather evidence | Do not let triage go overdue |

This is an **example for teams to build policy**, not a universal SLA across organizations.

### 8.1. Measuring SLAs Properly

Measure time to acknowledge, time to triage, time to confirmed decision, time to fix, time to verify, waiver age, and renewal counts separately. If findings are moved into `Needs investigation` to stop the SLA clock without an owner or deadline, metrics look artificially good.

## 9. Baseline: Managing Legacy Debt at Adoption Start

The initial scan on legacy code often generates a large finding set. A **baseline** records findings existing at adoption time so the team does not have to fix everything before beginning to block new bugs.

A baseline is useful when it:

- Ties to a specific commit, tool version, and ruleset.
- Identifies findings narrowly enough.
- Retains rule, location, logical fingerprint, and status.
- Distinguishes legacy debt from new findings.
- Has owners, a review cadence, and a reduction plan.
- Is never used to mask new findings or bugs whose nature changed.

### 9.1. Initial Baseline Example

Suppose the scan at commit `C0` finds:

```text
Legacy findings at C0:
  Nullness:        80
  Resource:        25
  Taint:           12
  Maintainability: 140
  Total:          257
```

The team can accept the 257-finding backlog to start the rollout, yet must break it into high-risk security findings, correctness, maintainability, false positives needing evidence, and duplicates needing merging.

Never record only `baseline count = 257` without preserving the list of logical findings.

### 9.2. A Baseline Is Not a Waiver

A baseline answers: **did this finding exist before the adoption milestone?** A waiver answers: **who is authorized to accept this risk, why, and until when?**

A SQL injection inside the baseline remains a real risk; the baseline only eases rollout, without making it safe. Security-critical findings may still need immediate action despite predating `C0`.

## 10. Blocking New Findings Without Forcing a Single Big-Bang Debt Fix

A common policy:

- Disallow new findings exceeding policy thresholds.
- Allow existing findings to remain tracked in the baseline.
- Once code fixes an old finding, prevent it from returning.
- If a change raises an old finding's severity or opens a new path, triage it as a new finding.
- Prevent baselines from growing indefinitely or absorbing new findings via arbitrary refreshes.

### 10.1. Diff-Based Gate

```text
Baseline at C0
     |
     v
Scan commit C1
     |
     v
Match logical findings
     |
     +---- New findings ------> Apply PR gate
     |
     +---- Unchanged old -----> Track backlog
     |
     +---- Updated old -------> Re-triage
     |
     +---- Resolved ----------> Verify and close
```

Match findings carefully. If fingerprints use only `(ruleId, filePath)`, a new bug in the same file can be misidentified as old debt. Use appropriate logical locations/traces and treat ambiguous matches as requiring review.

### 10.2. Do Not Use New-Only to Ignore Known Severe Findings

A policy blocking only new findings must not automatically exempt critical issues. Apply a **risk override**: high-impact findings still require an owner, mitigation, and deadline even if they predated the baseline.

## 11. Fixing Analyzer Configurations: Distinguishing Config Bugs from Code Bugs

In legacy projects, false alerts can stem from missing source sets, generated sources placed in inappropriate scope, incomplete classpath, wrong target Java version, unrun annotation processors, missing framework models or source/sink configs, outdated rulesets not supporting syntax, incompatible plugins, or tasks running on only one module.

Before editing code or suppressing, determine whether an alert reflects **code**, the **analyzer model**, or **execution configuration**.

| Cause | Symptom | Collaborators |
|---|---|---|
| Code bug | Valid rule, feasible path | Module owner/developer |
| Semantic false positive | Guard/contract/ownership proves safety | Developer + analyzer/security reviewer |
| Missing classpath/types | Unresolved symbols or call targets | Build/platform + module owner |
| Missing scope | Module/source set never ran | Platform owner |
| Wrong rule config | Rule/property misses intent | Platform + rule owner |
| Tool limitation | Rule cannot model framework/path | Security + platform |
| Incomplete run | Timeout/OOM/parser failure | Platform owner |

Never apply one fix to every kind of cause.

## 12. Managing Source Sets and Generated Code in Java Builds

A Gradle project may have source sets:

```text
src/main/java
src/test/java
src/integrationTest/java
build/generated/sources/annotationProcessor/java/main
```

A Maven project may use custom source directories or plugins adding generated sources. Determine:

- Which sources enter production artifacts?
- Which sources are compiled/tested?
- Is generated code supported by the analyzer?
- Which rules must apply to tests or integration tests?
- Does the analyzer require compiled classpath or source only?
- Are generated files scanned twice?

**Do not assume excluding all generated code is safe.** If generated sources are packaged and can introduce sinks or entry points, security policy may require bytecode analysis or scanning generated sources.

### 12.1. Illustrative Gradle Configuration Example

```kotlin
plugins {
    java
    pmd
}

pmd {
    toolVersion = "PINNED_VERSION"
    ruleSetFiles = files("config/pmd/ruleset.xml")
    ruleSets = emptyList()
}
```

This is a **conceptual config snippet**; check the project's plugin/Gradle version and `ruleSet` DSL. Never swap `PINNED_VERSION` with an arbitrary version and assume the build is verified.

After editing, verify that `pmdMain` or the equivalent task receives the proper input source sets, loads the actual ruleset, produces reports for the current commit, exhibits no unexpected `NO-SOURCE` or `SKIPPED`, and handles parse/type errors properly.

### 12.2. Structural Maven Plugin Example

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-pmd-plugin</artifactId>
    <version>PINNED_PLUGIN_VERSION</version>
    <configuration>
        <rulesets>
            <ruleset>config/pmd/ruleset.xml</ruleset>
        </rulesets>
    </configuration>
</plugin>
```

This is an **illustrative template**; verify goals, lifecycle bindings, plugin versions, and multi-module behavior. A plugin appearing in `pom.xml` does not prove `mvn verify` ran the analyzer on every module.

## 13. Rules for Reviewing Configuration Changes

Analyzer configurations can shift thousands of findings without touching a single line of Java. Therefore review:

- Which rules were added, removed, or changed in properties?
- Did priority/severity mappings change?
- Which source sets/modules were added or dropped?
- Did classpath and generated sources change?
- Did suppressions or exclude patterns widen?
- Which commit refreshed the baseline?
- How did raw finding counts change before/after?
- Are there sentinel tests proving rules still execute?
- Did reports and completion manifests change?
- Who approves if the change lowers coverage?

### 13.1. Dangerous Diff Example

```diff
- include: "src/main/java/**"
+ include: "src/main/java/com/acme/shared/**"
```

This diff can slash report counts simply because nearly every module dropped out of scope. It is not a harmless optimization. The PR must state **rationale, affected modules, risk, and approvers**.

### 13.2. Rule Edits Also Require Evidence

If a rule generates many false positives, do not delete it right away. Sample and label findings, pinpoint the noisy pattern, inspect properties/models, create a negative fixture, test the new config on the same corpus, compare both false positives and false negatives, and only then roll out.

## 14. In-Source Suppressions: Narrow and Traceable

Some analyzers support annotation or comment suppressions. Syntax and scope depend on the tool. Illustrative example of an annotation suppression:

```java
@SuppressWarnings("PMD.SomeRule")
void handleLegacyCallback() {
    // Exception must have justification in the governance system.
}
```

**Do not treat this annotation as universal syntax across every PMD rule or every analyzer.** Check rule IDs and suppression syntax for your exact tool/version. Some tools use custom annotations, XML exclusions, or out-of-source baselines.

### 14.1. Suppression Principles

- Smallest possible scope: statement/method/class as supported.
- Explicit rule ID rather than wildcards.
- Rationale linked to a traceable issue/waiver.
- Accountable owner.
- Expiration date or review schedule.
- Tests/evidence proving the exception.
- Never mask new findings in the same file/module.

### 14.2. Avoid Package-Wide Suppressions

If a package has one false positive from a framework callback, suppressing the whole package can mask a brand-new SQL injection. If the tool lacks sufficiently narrow suppressions, consider external waiver records or improving the rule model; never use wildcards as a quick fix.

## 15. Waivers: When Can an Exception Be Approved?

A waiver is a controlled decision to temporarily accept a finding or unmet policy that cannot be satisfied immediately. It is not proof that the finding is wrong.

Waivers may be needed when:

- A real risk exists, yet fixing immediately causes major migration or downtime.
- A legacy API cannot change in the current release.
- The analyzer does not yet model a framework, yet supplemental review evidence exists.
- A maintainability rule conflicts with an approved architectural constraint.
- Dependency/vendor code cannot be edited directly and alternative mitigations exist.

Never grant a waiver simply because "too many warnings," "CI is red," "nobody wants to fix it," "the tool is probably wrong," "this code has run for ages," or "the finding is in the baseline."

### 15.1. Mandatory Waiver Contents

```yaml
waiverId: "WAIVER-EXAMPLE-001"
finding:
  tool: "ExampleAnalyzer"
  ruleId: "JAVA_RESOURCE_002"
  logicalLocation: "com.acme.legacy.StreamAdapter#open"
  fingerprint: "reviewed-finding-identity"
decision:
  status: "APPROVED"
  justification: "Ownership is transferred to the caller by the documented API contract."
  evidence:
    - "API contract"
    - "Caller lifecycle test"
owner: "legacy-module-owner"
approver: "designated-risk-owner"
createdAt: "2026-12-14"
expiresAt: "2027-03-31"
mitigation: "Callers must close the returned stream; contract test enforces lifecycle."
reviewTrigger:
  - "Ownership contract changes"
  - "Callers are modified"
```

This is an **internal illustrative schema**, not a standard format of PMD, SARIF, or waiver-management products. Never place secrets or sensitive data in the record.

### 15.2. Waivers Must Bind to Logical Findings, Not Just Rule/File

Recording only `ruleId + filePath` can accidentally exempt a new finding in the same file. Use sufficiently narrow fingerprints/logical locations and require review if mapping is ambiguous.

### 15.3. Duration and Expiration Conditions

A waiver must expire or trigger review when its expiry date arrives, the owner leaves the team or module ownership transfers, contracts/implementations change, analyzer/rule versions shift materially, mitigations stop being tested, the finding spreads to new paths/sinks, or the risk approver revokes approval.

Never auto-renew indefinitely. Every renewal requires **current evidence and an approver**.

## 16. Approving False Positives Differs from Accepting Risk

**Verified false positive:**

- Rule claims a value may be null at a point.
- Reviewer proves a guard dominates the dereference.
- No mutation/alias alters the local.
- Conclusion: the condition reported by the rule does not occur within the analyzed scope.

**Accepted risk:**

- An untrusted data flow can reach a sink.
- The system has alternative mitigations or cannot fix immediately.
- Risk still exists or is not fully eliminated.
- An authorized person temporarily accepts it.

Do not label accepted risks as false positives to inflate analyzer precision. Tool quality reports become skewed and operators may forget the risk.

## 17. Exception Approval Workflow

```text
Developer / module owner
          |
          v
Create waiver request + finding identity
          |
          v
Evidence and impact review
          |
          v
Security/architecture consultation (if needed)
          |
          v
Risk approver decision
       /        \
   Reject      Approve
     |            |
 Fix or       Owner + expiry
 investigate  + mitigation
                  |
                  v
             Register waiver
                  |
                  v
         Periodic/triggered review
                  |
           Expire / renew / revoke
```

### 17.1. What Must the Approver Read?

- Exact finding and rule.
- Path or false-positive rationale.
- Impact and exploitability.
- Affected modules/callers.
- Existing mitigating controls.
- Why immediate remediation is not possible.
- Fix plan or exit condition.
- Owner and expiration.

A comment saying "approved by lead" is not auditable without knowing **which finding, which scope, and based on what evidence** the lead approved.

## 18. Baseline, Waiver, and Suppression Must Be Managed Separately

| Mechanism | Goal | Means Finding Is Wrong? | Requires Owner/Expiry? |
|---|---|---|---|
| Baseline | Mark debt predating adoption milestone | No | Needs owner and debt-reduction plan |
| Suppression | Hide/skip rule within a specific scope | No | Needs justification and scope review |
| False-positive disposition | Record verified wrong rule alert | Yes, under specific conditions | Needs evidence; re-check if code changes |
| Waiver | Time-bounded acceptance of risk/violation | No | Yes, mandatory |
| Exclusion | Omit a region from analysis | No | Needs scope approval and completeness impact |

Do not use a baseline file to replace a waiver system; do not use suppression annotations to replace false-positive classification.

## 19. Organizing Phased Quality Gate Rollouts

A legacy project should roll out in stages with exit criteria:

| Stage | Action | Transition Criteria |
|---|---|---|
| **0. Inventory** | List modules, builds, source sets, analyzers, and owners | Scope and owners established |
| **1. Observe** | Run advisory without blocking merges | Complete reports, valid provenance |
| **2. Triage** | Classify findings, create baseline and valid waivers | Findings have owners/statuses |
| **3. New-finding gate** | Block new findings exceeding policy | Diff/baseline sufficiently accurate |
| **4. Risk reduction** | Gradually fix old backlog by priority | Downward trend in risky findings |
| **5. Stronger gate** | Expand rules/scope or tighten thresholds | Precision, coverage, operations stable |
| **6. Continuous review** | Review waivers, configs, and tool versions | No unaddressed expired exceptions |

Do not advance stages merely because weeks have passed. Require evidence of **coverage, triage quality, completion, and operational readiness**.

### 19.1. Observe Mode Still Needs Finding Handling

Observe does not mean "run and ignore." Every finding should receive a module owner, rule identity, classification or investigating status, risk level, linked issue if needed, and baseline/waiver decisions where applicable.

If you skip triage during observe mode, the backlog grows larger and turning on gates later gets harder.

## 20. Quality Gates for New and Existing Findings

A policy may partition:

- **New findings:** block if exceeding threshold without a valid waiver.
- **Unchanged old findings:** track in backlog; critical still follows risk policy.
- **Updated old findings:** re-triage if path, sink, or impact changed.
- **Resolved findings:** close only after re-run and evidence.
- **Ambiguous findings:** never auto-merge into baseline; require review.
- **Incomplete scan:** gate must never PASS.

### 20.1. Gate Pseudocode

```text
function evaluate(scan, baseline, waivers, policy):
    if not scan.complete:
        return INCOMPLETE

    if not scan.matchesExpectedCommitAndRuleset:
        return INCOMPLETE

    if not scan.coverageIsComplete:
        return INCOMPLETE

    for finding in scan.findings:
        if finding.hasValidWaiver(waivers):
            continue

        state = compareWithBaseline(finding, baseline)

        if state == NEW and violates(policy, finding):
            return FAIL

        if state == UPDATED and riskChanged(finding):
            return REQUIRE_TRIAGE

        if criticalRisk(finding):
            return FAIL_OR_ESCALATE

    return PASS
```

This is illustrative logic. Real systems must define `complete`, `coverageIsComplete`, fingerprint matching, and waiver validity per tool/report format. Do not treat pseudocode as a drop-in library.

## 21. Checking Completeness Independently of Finding Count

A scan can yield an empty report because a module was excluded, rules were disabled, tasks returned `NO-SOURCE` or `SKIPPED`, parsers lacked Java syntax support, the analyzer hit timeout/OOM, classpath was missing, stale cached reports were reused, or converters dropped findings.

Maintain an independent inventory:

```text
Expected:
  module: gateway
  sourceSet: main
  requiredRuleGroups: nullness, taint, resource
  commit: C1

Observed:
  gateway/main: completed
  nullness: completed
  taint: timeout
  resource: completed

Decision: INCOMPLETE
```

Do not accept a scan as clean if mandatory taint rules failed to finish. Baselines and waivers apply **only after trustworthy results exist**; they never resolve incomplete analysis.

## 22. Managing Configuration Changes Like Product Changes

Every PR altering analyzers/builds should state:

1. **Goal:** fixing plugin bug, adding rule, tuning scope, or cutting noise?
2. **Scope:** which modules/source sets/rules are affected?
3. **Evidence:** before/after finding counts, which files changed status?
4. **Coverage:** how did expected/analyzed units change?
5. **Risk:** what bug classes could be missed?
6. **Migration:** which baselines or waivers need updates?
7. **Rollback:** if reports break or CI spikes errors, how do we revert?
8. **Approvals:** which module, platform, security/risk owners must review?

### 22.1. Classpath Change Example

A module uses reflection and runtime plugins. Previously the analyzer missed implementations due to a missing dependency. Adding the classpath may surface many new findings. This is **improved evidence**, not necessarily a code regression.

Save the classpath change, tool version, and new findings so reviewers distinguish "newly introduced bug" from "old bug newly detected."

### 22.2. Upgrading Analyzer Versions

Major upgrades can alter parsers, rule semantics, fingerprints, and reports. Do not auto-refresh the baseline immediately upon upgrading. Run side by side or on a labeled corpus, comparing new/vanished/updated findings, rule IDs/default configs, source mappings/code flows, parse errors/coverage, time/memory, and suppression behavior.

## 23. Addressing False Positives Without Degrading Rule Quality

A handling workflow:

1. Identify exact rule and version.
2. Read documentation, assumptions, and test samples.
3. Open source, callers/callees, and traces.
4. Check CFG, data flow, aliases, ownership, or sanitizers.
5. Create positive/negative fixtures if possible.
6. Identify root cause: missing model, rule bug, valid code pattern, or policy mismatch.
7. Choose a narrow fix: write clearer code, add contracts/models, fix the rule, or add targeted suppression.
8. Re-run the corpus to ensure other TPs are not lost.
9. Record disposition and reviewer.

### 23.1. Nullness Example

```java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

If the analyzer flags possible NPE on the last line, a reviewer can prove the guard dominates the dereference with no reassignment of the local. This can be a false positive for that nullness rule.

Yet if code uses a mutable field:

```java
if (this.value == null) {
    return 0;
}
callback.run();
return this.value.length();
```

`callback` may mutate the field; local-variable reasoning must not be used to suppress this case.

### 23.2. Refactoring Code to Express Contracts Better

Sometimes code can be written more clearly so the analyzer understands it:

- Use `Objects.requireNonNull` at contract boundaries.
- Use `try-with-resources` when a method owns the resource.
- Use `PreparedStatement` instead of SQL concatenation.
- Split methods to clarify guards and state.
- Add nullness/ownership annotations if supported by frameworks and tools.

Never add bogus annotations or meaningless checks solely to silence warnings. Contracts must match runtime truth.

## 24. Security Findings Need Dedicated Escalation

Findings involving authentication/authorization bypass, SQL/command injection, path traversal, deserialization or unsafe reflection, cryptographic misuse, secret exposure, and sensitive data flows may require a security reviewer even across modules.

Module owners remain responsible for coordinating fixes; security reviewers assess threats and mitigations.

### 24.1. Do Not Defer High Risks Merely Because They Predate the Baseline

A critical finding predating the baseline is not automatically exempt. The baseline manages new changes, while security policy decides whether immediate action is required.

If unable to fix immediately, the waiver must specify risk owner, exposure/impact, concrete mitigation and verification method, deadline and expiration triggers, remediation plan, or authorized long-term acceptance.

## 25. Measuring Adoption Effectiveness Without Incentivizing Hiding Findings

Do not measure only "total warnings down." Track:

| Metric | Meaning | Warning When Interpreting |
|---|---|---|
| New findings per change | New bugs introduced | Must keep scope/rules steady |
| Confirmed bugs fixed | Real bugs resolved | Separate duplicates |
| Baseline backlog | Remaining old debt | Do not just count; tier by risk |
| Active/expired waivers | Approved ongoing risks | Expired waivers must be handled |
| False-positive rate by rule | Rule noise | Needs corpus and consistent labels |
| Scan completion | Successfully run scope | Do not count skipped as complete |
| Time to triage/fix | Process efficiency | Prevent status-gaming to stop clocks |
| Coverage by module/rule | Policy coverage | Needs independent inventory |
| Config drift | Scope/ruleset changes | Every change must be explained |

### 25.1. Do Not Reward Shrinking Warnings via Suppressions

If the sole KPI is lowering total warnings, teams are incentivized to disable rules, exclude folders, raise thresholds, suppress entire classes, or refresh baselines to turn new findings into old ones.

Measure **raw findings, suppressed, baseline, new, resolved, and incomplete** together. Falling alert counts only matter when coverage and rule inventories stay intact.

## 26. Comprehensive Scenario: Billing Module with Legacy Debt

Suppose the first scan on the `billing` module reports:

```text
Nullness:          34
Resource:          12
Taint:               5
Maintainability:   60
Total:             111
```

The billing team cannot fix all of them in a single sprint.

### 26.1. Step 1 — Classify and Assign Owners

- 5 taint findings are triaged first by security reviewer and module owner.
- 12 resource findings are sorted by ownership and exceptional paths.
- 34 nullness findings are deduplicated by logical issue.
- 60 maintainability findings enter the backlog by module/callers.

### 26.2. Step 2 — Establish Baseline and Risk Override

- Findings existing at commit `C0` enter the baseline.
- Critical findings are not exempt merely for being old.
- New findings in PR `C1` are gated per policy.
- Waivers apply only to approved logical findings, never whole folders.

### 26.3. Step 3 — Assign Responsibilities

- Billing owner is accountable for the backlog.
- Developers owning each service implement fixes.
- Platform owner fixes classpath and reporting tasks.
- Security reviewer verifies taint/resource issues.
- Risk approver signs any waivers.

### 26.4. Step 4 — Verify Progress

After one cycle:

```text
Baseline findings:       111
Resolved and verified:    28
Still open:               78
Active waivers:            3
Expired waivers:           2
New findings:              4
Scan completion:        100%
```

You cannot declare adoption successful merely because the backlog fell from 111 to 78. Inspect the 4 new findings, 2 expired waivers, risk distribution, and whether the 28 findings were genuinely verified or vanished due to config edits.

### 26.5. Next Decisions

- Investigate the 4 new findings and fix per policy.
- Revoke or renew with evidence the 2 expired waivers.
- Prioritize high-impact backlog items.
- Confirm coverage/rulesets stayed intact.
- Report both raw findings and logical defects after deduplication.

## 27. Self-Check Exercises

### Exercise 1 — Ownership

A source-to-SQL finding starts in `gateway` and ends in `persistence`. Who should be primary owner and which groups must participate?

### Exercise 2 — Classification

An analyzer reports NPE, yet a guard proves the local cannot be null along the path to dereference. Is this false positive or accepted risk? What evidence should be recorded?

### Exercise 3 — Baseline

A repository has 300 findings on its first scan. Does the baseline mean those 300 issues are verified safe? Explain.

### Exercise 4 — Old Critical Finding

A critical SQL injection predated the baseline. Policy blocks only new findings. Should this finding be auto-exempted? Why?

### Exercise 5 — Config Change

A PR changes an include pattern from all production sources to a single package. Which questions need review before merging?

### Exercise 6 — Waiver

A resource finding is claimed to be a false positive because ownership transfers to the caller. List required fields of the waiver or false-positive disposition and needed evidence.

### Exercise 7 — Suppression

A developer uses a wildcard to suppress an entire package for one warning. What is the risk and how should it be narrowed?

### Exercise 8 — SLA

Why separate time to triage, time to fix, and time to verify? What happens if you measure only one combined SLA?

### Exercise 9 — Incomplete Scan

Task `pmdMain` returns `NO-SOURCE` in a module containing Java production files. Can the empty report count as clean? Who must fix it?

### Exercise 10 — False Positive and Accepted Risk

An exploitable SQL injection finding exists, yet the team decides to defer fixing due to a migration. Can it be labeled false positive? What is the right workflow?

### Exercise 11 — Upgrading Tool Version

After upgrading the analyzer, findings rise by 40%. Should the baseline be refreshed immediately? Which data must be compared?

### Exercise 12 — KPI

A team cuts warnings by 50% by disabling two rules. Why does an alert-reduction KPI not reflect better adoption? What else must be measured?

### Exercise 13 — RACI

Who is accountable for fixing bugs in a module? Who is accountable for maintaining build tasks? Who approves security waivers? Explain why these authorities must not be blurred.

### Exercise 14 — Closing Findings

A warning vanishes after a PR, yet the module was excluded in the same PR. Can it be marked resolved? What evidence is needed?

### Exercise 15 — Expired Waiver

A waiver expired while its mitigation remains in place. Can it be auto-renewed? Who must review and what information must be updated?

### Suggested Answers

- **Exercise 1:** Designate one coordinating owner, usually the module owner of the flow or service owning the logical defect; `gateway` and `persistence` collaborate, and a security reviewer assesses sources/sinks. Never let two modules pass the buck.
- **Exercise 2:** False positive if proven the guard applies to the exact local, the null branch terminates, and no mutation occurs. Record rule/version, location, path reasoning, and reviewer.
- **Exercise 3:** No. The baseline only records findings existing at milestone `C0`; they may still be real bugs requiring classification/prioritization.
- **Exercise 4:** Do not auto-exempt. Risk policy may demand immediate remediation or a waiver with mitigation, owner, and deadline.
- **Exercise 5:** Excluded modules/files/rules, rationale, coverage, raw findings before/after, security impact, sentinel tests, and approvers.
- **Exercise 6:** Logical finding identity, rule/tool, justification, owner, approver, expiry, mitigation, evidence that callers close the resource, and ownership contract.
- **Exercise 7:** Can mask new findings in the package. Use a narrow suppression by rule/location or an individual waiver with fingerprint and expiry.
- **Exercise 8:** Triage decides nature; fix changes code; verify proves the fix. One combined SLA hides bottlenecks and can be gamed via status changes.
- **Exercise 9:** No. This is an incomplete/scope gap. Platform owner checks source sets/task wiring; module owner confirms inventory.
- **Exercise 10:** No. This is accepted risk or unresolved risk. Needs security review, risk approver, mitigation, owner, expiry, and fix plan.
- **Exercise 11:** No. Compare rule semantics, TP/FP/FNs on corpus, scope, parser errors, fingerprints, report mapping, and time/memory before updating the baseline.
- **Exercise 12:** Rule inventory and coverage dropped; measure raw/suppressed/new/resolved, scan completion, recall corpus, waivers, and config diffs.
- **Exercise 13:** Module owner is accountable for module quality; platform owner is accountable for build tasks/configs; risk approver holds authority to accept security risk. Clear boundaries avoid self-approving changes affecting oneself.
- **Exercise 14:** No. The finding may have vanished due to excluded scope. Re-scan the proper module/rules and verify the code condition.
- **Exercise 15:** Do not auto-renew. Owner and risk approver review mitigations, risks, contracts, code changes, and a new deadline; record a new decision.

## 28. Checklist Before Introducing Static Analysis to a Legacy Project

- [ ] Inventoried modules, source sets, generated code, build systems, and analyzers.
- [ ] Every module has an owner, plus coordinating owners for cross-module findings.
- [ ] Defined RACI across developers, modules, platform, security, and risk approvers.
- [ ] Finding statuses separate bugs, false positives, accepted risks, duplicates, and incomplete.
- [ ] Defined finding closure criteria and re-run/test evidence.
- [ ] Baseline ties to commit, ruleset, and logical finding identity.
- [ ] Baseline does not auto-exempt security-critical findings.
- [ ] New findings compare against baseline using sufficiently narrow fingerprints.
- [ ] Rule, source set, classpath, and build task changes are reviewed.
- [ ] Suppressions avoid broad wildcards and include justification.
- [ ] Waivers include owner, approver, evidence, mitigation, and expiry.
- [ ] Expired waivers or triggered changes enter review.
- [ ] False positives are never used to disguise accepted risks.
- [ ] Quality gates distinguish `PASS`, `FAIL`, and `INCOMPLETE`.
- [ ] `NO-SOURCE`, `SKIPPED`, timeouts, OOM, and parser errors are handled properly.
- [ ] Separate SLAs exist for triage, fix, and verify.
- [ ] Security escalation exists for auth, injection, secrets, and sensitive-data flows.
- [ ] KPIs cover raw/new/resolved/suppressed/waived/incomplete and coverage.
- [ ] Pilot/observe stage precedes wide gate enforcement.
- [ ] Rollback plan and approvers exist for coverage-reducing changes.

## 29. Summary

Adopting static analysis in a long-lived Java project is an ongoing quality governance process. Analyzers can produce thousands of findings, yet **value emerges only when each finding is classified, assigned to the right person, handled by risk, and closed with evidence**. Module owners are accountable for module results; platform owners safeguard builds and analysis scope; security/architecture reviewers verify domain issues; risk approvers decide exceptions within authority.

Baselines enable phased rollout without forcing all old debt fixed at once, yet do not make old bugs safe. Suppressions should apply narrowly. Waivers require justification, evidence, owner, approver, mitigation, and expiry. Every change to rulesets, classpath, source sets, includes/excludes, or tasks requires review because it can alter detection capability without changing source code.

A strong adoption program combines **clear ownership, risk-prioritized backlogs, controlled configurations, phased quality gates, and metrics that do not incentivize hiding findings**. Then teams can bring static analysis into IDEs, builds, and CI step by step, shrink legacy technical debt, block new bugs, and retain evidence of what was truly analyzed.
