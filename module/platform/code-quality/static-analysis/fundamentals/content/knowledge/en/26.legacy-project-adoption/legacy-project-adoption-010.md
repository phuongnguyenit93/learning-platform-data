# Documenting Decisions and Re-Review Conditions for Configurations

When introducing static analysis into a Java project that has existed for many years, teams often face imperfect trade-offs: whether to enable all rules upfront, how many legacy alerts to retain, whether to exclude generated sources from certain checks, which JDK is standard, which modules scan first, who owns suppressions, and when exceptions must be revisited. These choices directly impact **bug detection coverage**, **CI signal**, **technical debt remediation cost**, and **developer trust**.

If decisions live only in a meeting or chat thread, months later others struggle to know why a rule was turned off, a directory excluded, or a warning accepted. Someone upgrading the JDK may accidentally break the configuration; security teams may mistake a temporary exception for a permanent waiver; a baseline may turn into a hiding place for new bugs.

This lesson belongs to the **Legacy Project Adoption** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The goal is learning how to document decisions, rationales, evidence, scope, accountable owners, and **re-review conditions for configurations** when applying Java static analysis to a legacy codebase.

**Core principle:** Every significant configuration needs **a purpose, justification, scope, owner, expiration or re-review trigger, and verification method**. Documentation is not bureaucracy to legitimize disabling rules; it ensures the team knows which risks it is accepting and what events will force reconsidering the choice.

## 1. Why Do Legacy Projects Need to Document Decisions?

A long-lived repository may contain:

- Multiple modules owned by different teams.
- Heterogeneous JDK and build-tool versions.
- Main sources, tests, generated code, and packaged library code.
- Thousands of findings predating analyzer introduction.
- Rules with varying precision across frameworks and modules.
- Legacy suppressions lacking current owners.
- Rarely modified components carrying high operational risk.
- CI lacking time or resources to scan everything on every pull request.

A configuration file alone cannot address these issues. You need explicit decisions on **rollout approach**, **measurement**, **exception handling**, and **re-evaluation**.

For example, a team excludes a generated directory from style rules because the generator produces unstable formatting. Without documentation, someone else may copy that exclusion into security rules and accidentally skip classes running in production.

### Questions That Must Have Answers

1. Why was this rule or profile enabled/disabled?
2. Which files/modules are affected?
3. What data justifies this choice?
4. Who is accountable for tracking and acting?
5. Which risks are accepted in the meantime?
6. When does the decision expire or need re-review?
7. How can we verify the configuration still behaves properly?
8. If the decision proves wrong, how can we roll back or narrow impact?

If these cannot be answered, the configuration may rest on unverified assumptions.

## 2. Distinguishing Configuration, Decision, and Evidence

These three are related yet do not replace each other.

| Component | Role | Example |
|---|---|---|
| **Configuration** | Controls tool execution | Enable SQL injection rule, exclude test-fixture directory |
| **Decision record** | Records approved rationale and choice | Exclude only style rules from generated sources |
| **Evidence** | Proves assumptions and outcomes | PoC, raw reports, test fixtures, build logs, finding stats |

A YAML file can state which rules are active, yet not explain why. A decision document can state why generated sources are excluded, yet if the build config disagrees with the doc, the system still misbehaves.

**Cross-check all three:** what the decision states, what the configuration executes, and what the evidence shows.

## 3. Decisions Should Have Explicit Scope

Never write a vague statement like "disable rules in legacy code." The phrase "legacy code" might span actively edited modules, security APIs, and production code.

Define scope using checkable attributes:

- Module or project path.
- Source set: main, test, integration test.
- Generated source path.
- Specific package or API.
- Rule ID and rule category.
- Analyzer/tool version.
- JDK/compiler matrix.
- Branch or pipeline.
- Analyzed artifacts/classpath.
- Applicable timeframe.

For example, a decision might be scoped to:

~~~text
Module: legacy-reporting
Source set: testFixtures
Rule category: style-only
Path: build/generated/testFixtures/**
Analyzer profile: java-style-v3
Expiry: 2027-03-31
~~~

This is an illustrative scope. In real adoption, use the repository's actual paths, rule IDs, and profiles.

**The more specific the scope, the lower the risk of accidentally widening an exception.**

## 4. Decision Records: One Record per Significant Decision

A structure close to Architecture Decision Records (ADRs) works well. Each record should include:

1. **ID and title:** unique identifier.
2. **Status:** proposed, accepted, superseded, rejected, or expired.
3. **Decision date:** when approved.
4. **Owner:** accountable person or team.
5. **Context:** problem and background.
6. **Decision:** specific choice made.
7. **Scope:** affected modules/rules/JDK/build.
8. **Alternatives:** options considered.
9. **Consequences:** benefits, costs, and risks.
10. **Evidence:** PoCs, logs, reports, tests.
11. **Review trigger/date:** conditions or date requiring re-review.
12. **Rollback/replacement:** how to change when assumptions break.

Not every minor tweak warrants a standalone ADR. Simple choices can live in configuration changelogs; however, security exceptions, broadly disabled rules, large baselines, or quality-gate changes should have traceable records.

## 5. Record Context Before Recording the Decision

Context explains **the problem to solve**, not merely the current state.

Example:

> Module `legacy-reporting` has many sources generated from an old template. The style checker reports massive formatting and naming issues in the output, yet the team does not edit these files directly because the generator overwrites them. Those classes are still packaged in the production JAR, so correctness and security checks must remain active.

This context reveals two distinct things:
- Why style rules may need a separate profile.
- Why all generated code cannot be excluded from analysis.

Good context also notes unknowns. If the team has not verified the generator version or inspected artifact outputs, write **unknown** and create a verification action.

## 6. Write Decisions as Checkable Behavior

A decision should use unambiguous phrasing, avoiding vague phrases like "temporarily lower checks" or "skip legacy code."

Example:

~~~text
Decision:
  - Keep correctness and security rules enabled for production
    generated classes.
  - Disable only formatting and naming rules for the
    generated-source directory.
  - Keep the generated source path in the bytecode scan.
  - Reassess after the generator template is upgraded.
~~~

This decision can be verified via effective rule configurations, generated source manifests, and artifact scan logs.

A phrase like "do not scan generated code" fails to clarify:
- Source or bytecode?
- Main or test?
- All rules or style only?
- Are generated classes in production artifacts?
- When does the exception end?

## 7. Alternatives and Reasons for Rejection

Recording considered options keeps future contributors from repeating the same debate.

Example for generated sources:

| Option | Benefit | Drawback |
|---|---|---|
| Exclude all generated sources | Less noisy reports, easy rollout | Risks missing runtime/security bugs |
| Enable all rules on generated sources | Broad coverage | Many findings hard to fix in outputs |
| Exclude style rules only | Cuts noise while keeping correctness/security | Needs explicit rule profiles |
| Move rules into templates/generator | Fixes at source | Time-consuming and upstream-dependent |
| Scan production artifact bytecode | Covers packaged classes | May miss source mappings and some source-level context |

A decision might choose **separate profiles plus a roadmap to fix generators**, rather than excluding all generated sources.

You do not need essays on every option. Record only the choices genuinely weighed and why they did not fit at the time.

## 8. Consequences: Document Both Benefits and Risks

Every decision has trade-offs. For instance:

**Benefits**
- CI shows fewer unactionable style warnings.
- Security rules still inspect generated production classes.
- Developers can focus on actionable findings.

**Costs**
- Must maintain separate profiles.
- Must inspect generated paths when generators change.
- Must ensure source and bytecode scans do not create confusing duplicates.

**Remaining risks**
- Source-level rules may not run on generated sources.
- Bug patterns detected only by source checkers may be missed in bytecode profiles.
- Flawed templates may keep emitting bad code until fixed.

**Mitigations**
- Assign a generator owner.
- Run security/correctness scans on production artifacts.
- Validate templates in CI.
- Revisit the decision when the generator upgrades.

A decision record listing only benefits misleads readers into thinking the choice has no trade-offs.

## 9. Legacy Baselines Need Rationale and Scope

When enabling an analyzer for the first time, a repository may have thousands of findings. A **baseline** spares the team from fixing everything simultaneously.

Yet a baseline must answer:
- Which commit produced the baseline?
- Which tool/rule/profile versions?
- Which modules/source sets were scanned?
- Were there timeouts or incomplete scans?
- Which findings were retained?
- Does the baseline contain suppressed findings?
- How is identity matched if lines or fingerprints shift?
- When is the baseline updated or reduced?

### Baselines Are Not Permanent Exemption Lists

A finding in a baseline remains a tracked issue. It only notes the finding existed at the reference milestone. Once code is fixed, the finding must be verified resolved. If the issue is recreated at a new call site, never auto-fold it into the old baseline.

Retain:
- Original raw report.
- Commit and tool versions.
- Fingerprint/identity algorithm if any.
- Finding counts by rule/category/module.
- Unknown or incomparable items.
- Baseline approvers and debt-reduction goals.

## 10. Distinguishing Baselines from Suppressions

| Mechanism | Meaning |
|---|---|
| **Baseline** | Marks findings already present at a reference revision |
| **Suppression** | Explicitly instructs the tool not to report or gate a specific finding |
| **Exclusion** | Omits part of scope from analysis |
| **Accepted risk** | Governance decision accepting a bounded risk |
| **False-positive disposition** | Conclusion that a specific finding reflects no bug in inspected context |

Do not use suppressions to replace baselines for thousands of findings. Nor use folder-wide exclusions to silence a single false positive.

### Examples

- Old unfixed NPE finding: can belong in the baseline.
- Rule misfiring at one call site due to a verified framework contract: may need a narrow suppression with rationale.
- Generated source exempt from style checks: can use rule-level profile/exclusion.
- Unscanned module: record a coverage gap, never treat as a clean baseline.

Each mechanism carries a distinct meaning and must be reported separately.

## 11. Suppressions Require Owners, Rationale, and Exit Conditions

A suppression should never be an unexplained annotation.

Example:

~~~java
@SuppressWarnings("ProjectSpecificRule")
void legacyAdapter() {
    // Existing behavior retained for a documented compatibility reason.
}
~~~

The snippet illustrates an annotation; real suppression syntax depends on the tool and rule. Accompanying records should include:

- Exact rule ID.
- Suppressed finding/location or symbol.
- Specific rationale.
- Related evidence or ticket.
- Owner.
- Creation date.
- Expiration date or review trigger.
- Narrowest feasible scope.
- Conditions for removing the suppression.

Never apply package/module-level suppressions when a finding sits in a single method, unless explicitly justified with an impact assessment.

### Suppressions Must Not Destroy Raw Evidence

Where platforms allow, retain raw results and flag suppressed items. This helps:
- Check whether suppressions are still needed.
- Catch shifts when tools/rules change.
- Account for accepted risks.
- Distinguish "no findings" from "hidden findings."

## 12. Accepted Risk Differs from False Positive

**False positive** is a finding reflecting no real issue under the checked context and semantics. **Accepted risk** is a real issue or risk that the organization chooses to temporarily accept for evaluated reasons.

Examples:
- A rule claims a value may be null, yet contracts/runtime invariants prove otherwise: can be a false positive in the rule's model.
- A SQL query has a dynamic table name from an allowlist that the tool fails to recognize: can be a false positive if evidence is complete.
- An old dependency has a known vulnerability yet cannot upgrade immediately: accepted risk, not false positive.
- A resource leak occurs only on a rarely used shutdown path: still potentially a real issue, even if temporarily accepted.

Never use the phrase "false positive" to downplay a real bug that is hard to fix.

## 13. Managing Exceptions as Lifecycle Records

An exception record may contain fields:

~~~yaml
# PSEUDOCONFIG: illustrates governance data, not a specific tool schema.
exception:
  id: "EX-2027-014"
  ruleId: "PROJECT_NULLNESS_RULE"
  scope:
    module: "legacy-reporting"
    symbol: "LegacyAdapter.convert"
  disposition: "accepted-risk"
  rationale: "External contract migration is scheduled."
  owner: "reporting-platform-team"
  evidence: "ticket-4821-and-analysis-review"
  created: "2027-01-15"
  reviewBy: "2027-04-15"
  exitCriteria:
    - "Upstream contract is non-null"
    - "Caller tests cover missing input"
  status: "active"
~~~

This is an illustrative example. Do not copy directly into tools without checking real schemas.

An exception needs:
- **Narrowest scope:** rule, finding, symbol, module.
- **Rationale:** why it cannot be addressed now.
- **Owner:** who tracks it.
- **Evidence:** what supports the decision.
- **Review date/trigger:** when to revisit.
- **Exit criteria:** conditions to remove it.

## 14. Review Dates and Review Triggers Differ

A **review date** is a scheduled date to revisit. A **review trigger** is an event forcing immediate re-evaluation.

Examples:
- Review date: end of every quarter.
- Trigger: module migrates to a new JDK.
- Trigger: generated code starts getting packaged into production.
- Trigger: upstream API changes contract.
- Trigger: rule upgrades and finding identities shift.
- Trigger: security incident touches an excluded region.

Recording a future date alone is insufficient if major changes happen earlier. Conversely, listing only triggers without scheduled reviews can leave exceptions unexamined forever if events go unmonitored.

### Re-Review Condition Template

~~~text
Review when ANY condition is true:
  - reviewBy date reached
  - module JDK/toolchain changes
  - analyzer or rule profile is upgraded
  - generator/template version changes
  - source/sink model changes
  - module ownership changes
  - production exposure changes
  - incident or audit finding affects this scope
~~~

## 15. Owners Must Be Actionable Roles

A decision record stating "Owner: team" may not suffice. Specify who is accountable:

| Role | Responsibility |
|---|---|
| Module owner | Verify semantics and fix code |
| Analyzer/platform owner | Maintain tools, plugins, rule profiles |
| Security owner | Evaluate accepted security risks |
| Build owner | Maintain task order, JDKs, and dependencies |
| Generator owner | Fix templates/schemas and generated artifacts |
| Exception approver | Approve exceptions within authority |
| Reviewer | Confirm evidence and exit conditions |

One person can hold multiple roles on small teams. What matters is **every action has clear accountability and decision authority**.

### Owners Are Not Just Tagged Names

An owner must have:
- Authority to fix or coordinate fixes.
- Access to evidence.
- Duty to respond when review triggers fire.
- A successor or receiving team when leaving the project.

## 16. Versioning Configurations and Decisions

Manage analyzer configurations as code:
- Store in the repository or a controlled config repository.
- Review via pull requests.
- Maintain change history.
- Have tests/validation.
- Pin tool/plugin/rule-pack versions.
- Maintain changelogs or decision records for significant edits.

Never edit configs straight in a dashboard without exporting or committing changes. If platforms support policy-as-code, version policies and tie them to commits.

### Illustrative Directory Structure

~~~text
quality/
  static-analysis/
    config/
      analyzer.yml
      rules/
        correctness.yml
        security.yml
        style.yml
      models/
        sources-sinks.yml
    decisions/
      ADR-001-baseline-rollout.md
      ADR-002-generated-source-scope.md
      ADR-003-jdk-toolchain.md
    exceptions/
      EX-2027-014.md
    fixtures/
      positive/
      negative/
      expected/
~~~

This structure is an example only. Projects may organize differently; the key requirement is **traceability from running configs back to corresponding versions and decisions**.

## 17. Decisions Must Link to Effective Configurations

Sometimes a config file in a repository is not the final config. Builds may:
- Merge multiple profiles.
- Override via environment variables.
- Use properties from CI.
- Enable/disable rules per module.
- Pull external models from a server.
- Apply suppressions or baselines from another service.

Therefore, evidence must retain the **effective configuration** at runtime, or a fingerprint/hash retrieving that exact config.

A decision claiming "SQL rules are always enabled" is meaningless if CI passes a property turning the rule off for production modules.

### What to Record per Run

- Commit and branch.
- Tool, plugin, and rule-pack versions.
- JDK/compiler.
- Effective rule IDs and parameters.
- Module/source-set scope.
- Exclusions and suppressions.
- Baseline identity.
- Report schema.
- Timeouts/skips/completion.
- Actual build tasks or Maven goals.

## 18. Rollout Decisions: Phased Yet Goal-Driven

A legacy project rollout sequence:

~~~mermaid
flowchart TD
    A["Inventory modules and toolchains"] --> B["Pilot module"]
    B --> C["Full baseline + triage"]
    C --> D["Tune rules and scope"]
    D --> E["Report-only period"]
    E --> F["Gate high-confidence new findings"]
    F --> G["Expand modules and rule categories"]
    G --> H["Periodic review and debt reduction"]
~~~

Stages:
1. Inventory repository and toolchains.
2. Pick a pilot representing main/test/generated code.
3. Run a full scan to understand the baseline.
4. Triage findings and identify gaps.
5. Run report-only to let developers acclimate.
6. Gate rules with sufficiently strong signal.
7. Expand modules and categories.
8. Track debt and review exceptions.

Each stage requires **exit criteria**, such as: all pilot modules have complete reports; no unexplained timeouts; owners claimed findings; critical rules have positive/negative fixtures.

Never let report-only become permanent without dates or transition criteria.

## 19. Quality Gates Should Be Recorded as Explicit Decisions

A gate may:
- Block new high-severity security findings.
- Block new correctness bugs across a trusted rule set.
- Warn without blocking for style.
- Fail when the analyzer fails to run or complete.
- Apply only to new code while legacy debt is addressed.

Record explicitly:
- Reference baseline.
- Rule IDs and severity mappings.
- Counting unit (raw findings, unique issues, or groups).
- Duplicate handling.
- Policy for incomplete reports.
- Whether suppressions/exceptions count.
- Who has override authority.
- Whether overrides expire.

### Fail-Open vs. Fail-Closed

If an analyzer fails:
- **Fail-open:** build can still pass yet must surface a coverage gap.
- **Fail-closed:** build fails due to lacking complete analysis evidence.

Neither fits every project. For critical security gates, fail-open introduces risk; for minor style rules, fail-closed can make pipelines fragile. Decisions must record rationale and re-review triggers.

## 20. Documenting Exclusions by Purpose, Not Gut Feel

An exclusion should state clearly:
- Input type excluded: source, bytecode, package, module, or generated path.
- Which rules are excluded.
- Why analysis is impossible or currently undesirable.
- What coverage gap is created.
- Whether compensating checkers cover it.
- Who is accountable.
- When to remove the exclusion.

Example:

~~~text
Exclusion:
  Path: build/generated/testFixtures/**
  Rule categories: formatting, naming
  Retained categories: correctness, security
  Reason: generated output is overwritten by generator
  Alternative control: validate generator template and scan production bytecode
  Owner: test-infrastructure
  Review trigger: generator major upgrade
~~~

This describes policy, not tool config syntax.

**Never use one shared exclude path across all rule categories.** A file may be unsuited for style checks yet still need SQL injection, secrets, or resource checks.

## 21. Re-Review Conditions Driven by Technical Changes

| Event | Decision Needing Review | Evidence to Collect |
|---|---|---|
| JDK/compiler upgrade | Plugin compatibility, source/bytecode coverage | Version matrix, build logs |
| Analyzer/rule pack upgrade | Rule IDs, severities, fingerprints, baseline | Release notes, raw report diff |
| Gradle/Maven upgrade | Task graph, plugin execution, cache | Build scans/logs |
| Generator upgrade | Generated source scope and exclusions | Source/artifact hashes |
| Dependency API change | External models, nullness/taint contracts | Resolved classpath, contract tests |
| Module owner transfer | Exception ownership | Handover confirmation |
| Architecture/call-graph shift | Incremental scope and entry points | Analysis comparison |
| Security incident | Related exclusions/accepted risks | Incident review, affected paths |
| Deployment change | Production scope and severity policy | Artifact manifest |
| Rising timeouts | Resource budget and full-scan schedule | Run metrics, skipped methods |

Every trigger should attach to a concrete action: open a review ticket, run full controls, update an ADR, or remove an exception.

## 22. Re-Review Conditions Driven by Operational Data

Not only source changes trigger reviews. Metrics can also warn that configurations have gone stale:

- New findings drop unusually to 0 after a task change.
- Timeout rates climb.
- Modules yield empty reports despite heavy source churn.
- Suppression counts climb steadily.
- Overdue exceptions remain unreviewed.
- A rule shows high false-positive rates in a specific framework.
- A category has zero findings with unclear coverage.
- Build durations exceed budgets.
- Developers routinely disable plugins locally.
- Security findings emerge in excluded areas.

A good dashboard should distinguish:
- **Zero findings** after completed analysis.
- **Zero displayed findings** after filters.
- **Zero generated findings** because rules did not run.
- **No report/incomplete run** because tasks failed or errored.

Never use a falling warning chart as proof of rising quality without confirming coverage.

## 23. Periodic Reviews and Expiration

A review schedule might split into:
- **Every sprint:** new exceptions and critical security findings.
- **Every quarter:** baseline trends, suppressions, and module coverage.
- **Before major releases:** full-scope reports and accepted risks.
- **On JDK/analyzer upgrades:** compatibility and rule migration.
- **Post-incident:** all decisions touching affected code paths.

These are suggestions, not a mandatory cadence. Frequency should match risk levels, churn speed, and cost.

### Expiry Does Not Auto-Resolve Issues

When an exception reaches its expiration date, the system should not silently delete the suppression if doing so breaks builds without triage. Instead:
1. Notify the owner and approver.
2. Re-run rules/scans on the corresponding scope.
3. Verify exit criteria.
4. Renew with justification or remove the exception.
5. Record the new decision and evidence.

Never auto-renew merely because the owner failed to respond. Security exceptions may require policy escalation.

## 24. Managing Finding Debt as a Targeted Backlog

Legacy baselines should partition into actionable groups:
- Security/high impact.
- Correctness capable of production failures.
- Resource/lifecycle.
- Reliability/performance.
- Maintainability/style.
- Verified false positives.
- Unknown/untriaged.

A backlog should track:
- Owner/module.
- Issues per rule.
- Priority level.
- Quarterly or release reduction targets.
- Dependencies/blockers.
- Exit evidence.
- Decision/exception links.

Never measure only "total warnings down." Totals can fall because rules were disabled or scope shrank. Track **coverage, verified fixed issues, and new issues**.

## 25. Complete Decision Record Example: Generated Sources

~~~markdown
# ADR-002: Retaining Security Analysis for Generated Production Code

Status: Accepted
Owner: Platform Security + Build Engineering
Date: 2027-01-15

## Context
Several clients and mappers are generated from schemas.
Style findings in generated outputs are hard to fix directly because the generator overwrites them.
These classes are packaged into production artifacts.

## Decision
- Exclude formatting/naming rules from generated outputs.
- Keep correctness and security rules enabled.
- Analyze generated production bytecode after compilation.
- Add a generator-template validation fixture.
- Keep test-only generated fixtures under a separate profile.

## Alternatives
- Exclude all generated code: rejected because runtime classes remain exposed.
- Keep all style rules: rejected due to low-actionability noise.

## Consequences
- CI report is more actionable.
- Build configuration needs separate rule profiles.
- Bytecode scan must include production generated classes.

## Review triggers
- Generator major version changes.
- Generated output begins to contain new runtime behavior.
- Analyzer changes source/bytecode coverage.
- Security incident touches generated client code.

## Evidence
- Build artifact manifest.
- PoC report for source and bytecode.
- Positive/negative generated-code fixtures.
~~~

This is an **illustrative template**, not an approved decision from a real project. What matters is having rationale, alternatives, consequences, owners, evidence, and triggers.

## 26. Decision Record Example: Legacy Module Baseline

~~~markdown
# ADR-004: Baseline and Quality Gate for legacy-reporting

Status: Accepted
Owner: Reporting Team
Baseline revision: <commit>
Analyzer profile: <versioned-profile>

## Context
The module has many pre-existing findings prior to enabling static analysis.
Blocking everything immediately would disrupt releases.

## Decision
- Keep all raw findings in the baseline.
- Gate confirmed new high-risk findings.
- Do not suppress existing security findings automatically.
- Assign owners to critical legacy issues.
- Review baseline after each analyzer upgrade.

## Consequences
- Existing debt remains visible.
- New high-risk regressions are blocked.
- Baseline identity migration requires review.

## Review triggers
- Security incident.
- Rule/profile upgrade.
- Module ownership or JDK change.
- Quarterly debt review.

## Exit criteria
- Critical findings fixed or explicitly accepted by security owner.
- Baseline count and coverage report reviewed.
~~~

If an old security finding remains unfixed, the baseline should not render it invisible. It still needs an explicit owner and disposition.

## 27. A Checkable Decision-Management Schema

~~~yaml
# PSEUDOCONFIG: governance model, not a specific analyzer schema.
decision:
  id: "ADR-004"
  title: "Baseline for legacy-reporting"
  status: "accepted"
  owner: "reporting-team"
  scope:
    modules:
      - "legacy-reporting"
    sourceSets:
      - "main"
    ruleCategories:
      - "correctness"
      - "security"
  context: "Existing findings predate rollout."
  rationale: "Gate new high-risk findings while tracking legacy debt."
  alternatives:
    - "Fail on every existing finding"
    - "Suppress all legacy findings"
  evidence:
    - "baseline-report"
    - "build-run-log"
    - "fixture-results"
  review:
    by: "2027-04-15"
    triggers:
      - "analyzer-upgrade"
      - "jdk-change"
      - "security-incident"
  exitCriteria:
    - "critical-findings-remediated-or-approved"
~~~

Fields are examples for structuring data; real schemas need validation and appropriate owner/status rules. Avoid storing secrets or sensitive source snippets in decision records unless necessary.

### Validating Records

A validator can check:
- Unique IDs.
- Status within allowed values.
- Non-empty owner.
- Scope contains at least one concrete identifier.
- Accepted risks include rationale/evidence.
- Exceptions have review dates or triggers.
- Expired records are no longer applied without fresh decisions.
- Config commits link to decision IDs.

## 28. Linking Decisions to Configuration Changes

When updating rule profiles:
1. Open a config-change PR.
2. Link the decision record or exception ID.
3. State affected rules/modules/source sets.
4. Attach before/after raw reports if available.
5. Run validations and fixture tests.
6. Reviewers confirm both scope and rationale.
7. After merge, verify effective configuration in CI.
8. Update decision status once rollout finishes.

For example, a PR enabling a SQL injection rule should record:
- Rule ID/version.
- Source/sink models.
- Scanned modules.
- Baseline impact.
- Resulting suppressions/exceptions.
- Quality gate behavior.
- Rollback plan if tasks break builds.

Never merge a broad rule-disabling change merely for a red build without recording scope and expiration.

## 29. Drift: When Documentation and Configuration Diverge

Configuration drift occurs when:
- Config files change yet ADRs go un-updated.
- ADRs are superseded yet suppressions remain.
- CI pulls server profiles differing from the repository.
- Rule versions change while decisions still cite old versions.
- Owners change teams without handing over exceptions.
- Review dates pass yet gates keep running unchanged.
- New directories are added outside old scopes.

Controls:
- Validate decision IDs inside configs.
- Generate periodic effective-config reports.
- Find suppressions missing owners/expiries.
- Alert on expired exceptions.
- Compare actual scope against recorded scope.
- Require decision updates on rule/profile edits.
- Re-check after build/JDK migrations.

Documentation should not be static wiki pages. It must relate directly to **executed configs and per-run evidence**.

## 30. Rollback and Replacing Decisions

A decision may need revision if:
- The analyzer severely impacts builds.
- A new rule has higher false positives than expected.
- JDK/toolchain loses compatibility.
- Scope was misconfigured.
- An incident proves risk exceeds assumptions.
- Operational cost breaches budget.

Prepare rollbacks:
- Previous config/profile version.
- Commit or artifact to revert to.
- Which rules/gates temporarily change.
- Temporary incurred risk.
- Approving owner.
- Date/trigger ending the temporary measure.
- How to restore and verify.

**Rollback must not erase history.** Keep old decisions marked `superseded`/`rejected` and create a new record explaining why things changed.

## 31. Handing Over to a Module Owner

When a module changes teams or owners, hand over:
- Active tool/rule profile.
- JDK/build matrix.
- Scope/exclusions.
- Baseline revision.
- Active exceptions/suppressions.
- Unresolved high-risk findings.
- Custom models/rules.
- Review dates/triggers.
- CI dashboard/report locations.
- Known limitations.

An exception lacking a new owner should be flagged **orphaned** and routed for review. Never assume the previous owner stays accountable after changing teams.

## 32. Decision Review Checklist

~~~text
Decision:
  [ ] Specific ID and title exist
  [ ] Context states real problem
  [ ] Scope names modules/rules/source sets explicitly
  [ ] Alternatives and rationales recorded
  [ ] Consequences include benefits and risks
  [ ] Evidence is traceable
  [ ] Owner and approver clear
  [ ] Review date or trigger exists
  [ ] Exit criteria are checkable
  [ ] Rollback/replacement considered

Configuration:
  [ ] Config versions pinned
  [ ] Effective configuration verified
  [ ] No exclusions wider than decision
  [ ] Suppressions have owner/rationale
  [ ] Baseline has revision and source report
  [ ] Main/test/generated scope clear
  [ ] CI tasks and completeness verified

Governance:
  [ ] Place exists to track expired exceptions
  [ ] Owner handover process exists
  [ ] Review schedule exists
  [ ] Incident/trigger handling workflow exists
~~~

## 33. Common Misconceptions

| Wrong Claim | Correct Understanding |
|---|---|
| "A config file explains everything." | Configs show runtime behavior; decision records explain rationale and consequences. |
| "Legacy code can be exempted from all rules." | Scope by rule and risk, never blanket-exempt everything. |
| "Baseline means those findings are accepted." | Baselines only record state at a milestone; findings still require management. |
| "Suppression and false positive are identical." | Suppression is a mechanism; false positive is a conclusion about a specific finding. |
| "Accepted risk equals false positive." | Risk may be real yet conditionally accepted. |
| "A review date is enough." | Technical-change and incident triggers are also required. |
| "Owner is a generic team name." | Actionable roles, authority, and handover duties are required. |
| "Generated code needs no scanning." | Generated classes can run in production and carry security bugs. |
| "A clean report proves the config is right." | Rules may be disabled, scope missing, or analyzers unrun. |
| "Disabling rules is how you handle false positives." | Assess models, narrow suppressions, or fix rules; broad disabling opens coverage gaps. |
| "ADRs need writing only once." | Decisions must update when triggers fire or choices are superseded. |
| "Rollback means deleting new configs." | Retain history, rationale, and temporary-state risks. |
| "No need to record alternatives." | Future contributors may repeat previously evaluated and rejected options. |
| "Documentation slows down rollouts." | Concise, concrete records cut future investigation, handover, and change times. |
| "Quality gate thresholds are purely technical choices." | Gates are also choices about risk, owners, and operations. |

## 34. Self-Check Exercises with Answers

### Exercise 1. Excluding Generated Code

A module excludes the entire `generated` directory from all rules because outputs come from a generator.

**Question:** What does this decision miss?

**Answer:** It misses distinguishing rule categories and execution locations. Generated classes may run in production; consider excluding style rules only, keeping correctness/security, and inspecting bytecode/artifacts.

### Exercise 2. Baseline

A baseline holds 2,000 findings yet records no commit, tool version, or scan completeness.

**Answer:** Insufficient traceability. Build baselines with revision, tool/rule profile, scope, raw reports, timeouts/skips, and approvers.

### Exercise 3. Suppression

A SQL injection warning is suppressed because "the tool misreported."

**Question:** What must be added?

**Answer:** Rule ID, finding/location, evidence on source/sink/allowlist, specific rationale, owner, review date, and removal condition. If the risk is real yet unfixed, record accepted risk instead of false positive.

### Exercise 4. Accepted Risk

A dependency has a known vulnerability yet cannot upgrade in the current release.

**Answer:** This is conditional accepted risk, not a false positive. Requires owner, impact, mitigation, review date, and exit criteria.

### Exercise 5. Rule Profile Change

A pull request disables the nullness rule across the entire repository to reduce build failures.

**Answer:** Scope is overly broad if the issue sits in one module. Analyze findings, consider narrow baselines/exceptions, record the decision and re-review triggers; never shut off repo-wide out of gut reaction.

### Exercise 6. Review Trigger

An exception is scheduled for end-of-quarter review, yet next week the module upgrades its JDK and analyzer plugin.

**Answer:** Technical triggers must activate review immediately, not wait for the scheduled date.

### Exercise 7. Owner Leaves Team

A suppression lists as owner a developer who switched teams.

**Answer:** Mark orphaned, find a new owner authorized to act, and review rationale/expiry. Never assume the suppression stays valid.

### Exercise 8. Green Build

CI builds succeed yet analyzer tasks were skipped by a profile.

**Answer:** Cannot conclude code is clean. Effective configurations and task execution must be verified; reports must record the coverage gap.

### Exercise 9. Generated Sources and Security

Style findings in generated code are numerous, and security findings can appear there too.

**Answer:** Use rule-level profiles: omit style if low actionability, keep security/correctness for production classes, and assign an owner for generators/templates.

### Exercise 10. Upgrading Analyzers

A new analyzer changes rule IDs and fingerprints, causing the current baseline to report floods of new bugs.

**Answer:** Check migration notes, map rules/identities, run raw comparisons on the same revision, update the baseline under control, and record the upgrade decision.

### Exercise 11. Expired Review Date

An exception expires while the issue remains unfixed.

**Answer:** Do not auto-renew. Owner and approver must review evidence, risk, and mitigations, then decide on a justified renewal or remove the exception.

### Exercise 12. Module-Wide Exclusion

A legacy module has not been scanned due to long build times.

**Answer:** Record coverage gap, owner, rationale, scope, and triggers. Consider tiered options or scheduled full scans; never mark the module "clean."

### Exercise 13. Effective Config

Repository config enables a rule, yet a CI environment variable turns it off.

**Answer:** Documentation and executed config have drifted. Save effective configurations, fix the override, or update the approved decision.

### Exercise 14. False Positive or Accepted Risk?

The analyzer reports path traversal; code uses a tested allowlist unrecognized by the tool's model.

**Answer:** Can be a false positive if evidence proves all inputs are constrained properly. Save tests/contracts and narrow suppressions; never write just "validated."

### Exercise 15. Decision Missing Alternatives

An ADR states only "chose tool A" without explaining why tool B was rejected.

**Answer:** Future readers struggle to understand trade-offs and may repeat evaluations. Add genuinely weighed options alongside evidence-based reasons.

### Exercise 16. Fail-Open Gate

A security analyzer times out yet CI passes without generating coverage warnings.

**Answer:** The pipeline hides an unverified state. Require an explicit fail-open/closed decision and at least emit incomplete warnings, owners, and risk-based escalation.

### Exercise 17. Rollback

A new rule causes massive false positives after an upgrade.

**Answer:** You can roll back the profile/version via a time-bounded decision, retain raw reports, record temporary risks, owners, and retry conditions. Never delete upgrade history.

### Exercise 18. Scope Change

A generated class previously test-only starts getting packaged into the production JAR.

**Answer:** Scope/risk assumptions changed; immediately review exclusions, rule profiles, and bytecode coverage.

### Exercise 19. Documentation and Config Mismatch

An ADR states only naming rules are excluded, yet the build config excludes security rules too.

**Answer:** This is severe configuration drift. Restore config to match the decision or issue a newly approved decision; inspect raw reports and coverage gaps during the drift window.

### Exercise 20. Which Decisions Need an ADR?

A minor threshold tweak on a style rule in an experimental module, immediately revertible.

**Answer:** Probably needs only a changelog/PR rationale. Conversely, broadly disabling security rules, changing baselines, accepting risks, or altering quality gates warrant explicit decision records.

## 35. Quick-Reference Process

~~~text
1. Identify the issue and scope needing a decision.
2. Gather evidence: raw reports, build, JDK, scope, rule profile.
3. Record context and unknowns.
4. List alternatives and trade-offs.
5. Write the decision as checkable behavior.
6. Record consequences, coverage gaps, and accepted risks.
7. Assign owner, approver, and handover party.
8. Set review dates, triggers, and exit criteria.
9. Link the decision to the config commit/effective config.
10. Test tasks, scope, reports, and quality gates.
11. Track exceptions, baseline debt, and configuration drift.
12. When triggers fire, review, supersede, or roll back with history preserved.
~~~

## 36. Summary

In legacy Java projects, static analysis always demands trade-offs across scope, baselines, generated code, rule profiles, JDKs, and CI. **A decision is truly useful only when others can understand why it was made, where it applies, what risk remains, and what forces the team to revisit it.**

Keep **configuration**, **decision records**, and **evidence** distinct while linking them together. Baselines are not suppressions; suppressions are not false positives; accepted risks are not false alerts; green builds do not prove scanners checked enough. Every major exception requires narrow scope, an owner, rationale, review triggers, and exit criteria. Every change to JDK, analyzer, generator, dependency, ownership, or incidents can invalidate old assumptions.

Whenever adjusting a configuration in IDE, build, or CI, ask: **"Which goal does this decision protect, what coverage gap does it open, who is accountable, and what event forces us to review again?"** Clear answers let teams manage technical debt deliberately, prevent indefinite exceptions, and sustain static analysis quality over years of development.
