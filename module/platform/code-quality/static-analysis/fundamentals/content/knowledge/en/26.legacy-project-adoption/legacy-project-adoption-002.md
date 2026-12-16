# Choosing Useful Rule Sets Before Increasing Coverage

## Learning Objectives

A long-lived Java project may contain many modules, frameworks, internal libraries, generated code, and historical design decisions that are no longer fully documented. When introducing static analysis for the first time, turning on hundreds of rules at once often produces an overwhelming list of alerts. The development team does not know where to start, time meant for fixing new bugs is spent cleaning up old debt, and important warnings can be buried in noise.

A more effective approach is to **select a small set of rules with clear value**, pilot them on a representative scope, measure alert quality and remediation cost, and then expand deliberately. The goal is not to achieve the highest rule count or percentage of scanned files. The goal is to reduce risk and prevent new bugs at a level of noise, cost, and disruption that the team can sustain.

This lesson belongs to the **Legacy Project Adoption** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. Its content applies the principles of static analysis of source code and bytecode, control flow, data flow, abstract interpretation, bug-detection rules, and security risks to bringing Java tools into the IDE, build, and CI of a long-lived codebase.

After this lesson, you will be able to:

- Distinguish **rule coverage** from the **practical value** of a static analysis program.
- Catalog rules by risk type, analysis scope, confidence, noise level, and fixability.
- Select an initial rule set for a legacy Java project based on evidence rather than enabling the entire default configuration.
- Design a pilot representative of multiple modules and code styles.
- Evaluate false positives, false negatives, duplicate warnings, baselines, and remediation costs.
- Roll out in phases: observe, selectively fix, block new issues, and then expand scope.
- Establish maintainable severity, suppression, ownership, and quality gate policies.
- Measure effectiveness via defect trends, resolution time, and risk reduction rather than closed-finding counts alone.

## 1. The Specific Challenge of Legacy Codebases

In a new project, a team can agree on coding standards and enable rules from day one. With a legacy project, the situation is more complex:

- Code has accumulated over years, across multiple teams and styles.
- Some modules no longer have clear owners.
- Java versions, compiler flags, and frameworks may differ across modules.
- There are generated sources, vendor code, adapters, migrations, and test fixtures.
- Some bugs have existed for a long time without causing incidents; others are newly surfaced when execution paths change.
- Many alerts sharing the same root cause can repeat across hundreds of call sites.
- Fixing one warning can alter an API or behavior that many callers depend on.

If you enable every rule and demand everything be fixed before continuing development, the project risks grinding to a halt. If you only enable the easiest rules and never expand, critical risks may go unchecked.

Therefore, static analysis should be treated as **a phased quality improvement program** with goals, scope, owners, a remediation budget, and measurement criteria.

### 1.1. Three Questions to Answer Before Choosing Rules

1. **Which risks need to be reduced first?** For example, null errors causing crashes, resource leaks, injection, wrong-layer dependencies, or dangerous Java APIs.
2. **Which rules can detect those risks in this codebase?** You need to know whether the rule analyzes source or bytecode, and whether it understands the relevant frameworks and call paths.
3. **Can the team act on the results?** A true finding without an owner, a way to reproduce, or a fix path may add to the backlog without reducing risk.

A rule is only useful when the full chain exists: **accurate detection -> accountable person understands -> actionable fix -> verified result**.

### 1.2. Example: The Same Rule Group Has Different Value Across Two Projects

| Context | Rules to Prioritize | Reason |
| --- | --- | --- |
| Service processing many files and streams | Resource leaks, close handling | Risk of leaking file descriptors or sockets |
| API receiving external input and building SQL | Taint/source-to-sink, parameterized queries | Untrusted data can influence queries |
| Monolith with overlapping packages | Dependency direction, cycles | Reduce circular dependencies and change cost |
| Legacy app using nullable wrappers widely | Nullness, unboxing, dereference | Runtime errors may appear on lightly tested paths |
| Library using many generics/raw types | Type safety, unchecked casts | Reduce type errors deferred until runtime |
| Modules with inconsistent conventions | A small style set | Establish shared baseline once standards are chosen |

There is no single starter rule list right for every project. **Usage data, incident history, and codebase structure** dictate priority order.

## 2. Coverage Does Not Equal Effectiveness

Coverage can be measured in many ways:

- Percentage of modules with the analyzer enabled.
- Percentage of source or class files analyzed.
- Number of enabled rules.
- Percentage of rules with test fixtures.
- Percentage of findings triaged.
- Percentage of new changes passing through a quality gate.

These numbers are useful for understanding how far the system is deployed, but **they do not directly tell you how much risk has been reduced**.

For example:

- Enabling 300 rules where 250 produce only low-impact style warnings.
- Enabling 8 high-confidence rules that catch resource and SQL bugs in critical entrypoints.
- Scanning 100% of files while the analyzer does not understand framework sources or fails to complete several modules.
- Scanning 70% of modules while the remaining 30% are generated code or vendor libraries outside fix scope.

You cannot conclude the first configuration is better simply because it has more rules or higher file coverage.

### 2.1. Four Types of Coverage to Distinguish

| Type | Question | Example Evidence |
| --- | --- | --- |
| **Module coverage** | Which modules are included? | Module list in CI |
| **Code coverage** | Which sources/classes are actually scanned? | Import scope, scan report |
| **Rule coverage** | Which properties/rules are activated? | Rule profile and config |
| **Analysis completeness** | Did analysis complete on the committed scope? | Scanner status, missing classpath, timeouts |

A "100% scan" report is meaningless without stating **100% of what set**, which rules ran, and whether results completed.

### 2.2. Good Coverage Must Align with Risk

If the payment module is not scanned while several auxiliary modules are scanned completely, the overall percentage may still look high. Yet critical risks may reside in the unanalyzed module.

Tie coverage to **critical assets and flows**: authentication, authorization, sensitive data, payments, file uploads, message processing, database queries, and public APIs.

## 3. Cataloging Rules Before Enabling Them

Do not start by enabling a tool's entire default profile. Catalog the rules or rule groups under consideration, including at minimum:

- Rule ID and name.
- Property category: correctness, security, reliability, architecture, maintainability, style.
- Tool and version.
- Analysis model: source/AST, bytecode, CFG, dataflow, taint, dependency graph.
- Scope and prerequisites to run.
- Impact severity if violated.
- Expected confidence in the codebase.
- Observed noise/false-positive rate.
- Fixability and estimated effort.
- Owner or responsible team.
- How to test the rule and quality gate.

### 3.1. Inventory Template

```text
RULE_ID:
RULE_GROUP:
TOOL_AND_VERSION:
PROPERTY:
ANALYSIS_MODEL:
SCOPE:
SEVERITY_IF_TRUE:
CONFIDENCE_ESTIMATE:
OBSERVED_FINDINGS:
FALSE_POSITIVE_EXAMPLES:
FIXABILITY:
ESTIMATED_REMEDIATION_COST:
OWNER:
TEST_FIXTURES:
GATE_MODE:
KNOWN_LIMITATIONS:
```

This is a governance template that the team can adapt, not a mandatory schema of Checkstyle, PMD, SpotBugs, or a SAST platform.

### 3.2. Distinguishing Rule from Policy

- **Rule** determines when a finding is produced.
- **Severity** classifies impact or priority level.
- **Confidence** expresses the certainty of evidence as defined by the tool/team.
- **Baseline** records pre-existing findings.
- **Suppression** excludes a specific finding from results or gates under defined conditions.
- **Quality gate** determines which findings fail a build/PR.

Do not use a policy-layer action to pretend a rule has improved. For example, lowering severity or adding suppressions may make CI green without making the detector more accurate.

## 4. Selecting Rule Groups by Risk, Not Tool Name

A useful grouping for Java projects:

| Group | Property to Protect | Example Rule Family | Typical Analysis Data Needed |
| --- | --- | --- | --- |
| **Correctness** | Avoid incorrect behavior or unexpected exceptions | Null dereference, bad API usage, equals/hashCode contract | AST, types, CFG, dataflow, or bytecode |
| **Security** | Prevent dangerous data paths | SQL injection, command injection, path traversal, weak crypto usage | Taint/source-sink, call graph, API model |
| **Reliability** | Manage lifecycle and state | Resource leaks, thread misuse, ignored return values | CFG, ownership/typestate, bytecode |
| **Architecture** | Preserve module boundaries | Dependency direction, cycles, forbidden package access | Bytecode dependency graph |
| **Maintainability** | Reduce complexity and coupling | Complexity, duplication, excessive coupling | AST, metrics, dependency graph |
| **Style/convention** | Standardize coding style | Naming, imports, formatting, forbidden syntax | Tokens, AST, source |
| **Compatibility/API** | Preserve compatibility during upgrades | Deprecated APIs, incompatible signatures, unsafe migration | Compiler/type model, API diff |

Rule groups can overlap. An API bug can be both correctness and security. The purpose of grouping is to aid **prioritization and assignment**, not to force every finding into a single exclusive label.

## 5. Selecting Rules Using Five Criteria

A good starter rule typically has:

1. **Significant impact:** if violated, the consequence matters to the system.
2. **Sufficiently high confidence:** findings have concrete evidence and rely little on guesswork.
3. **Actionability:** an owner, fix approach, and verification method exist.
4. **Acceptable operational cost:** reasonable runtime and triage time.
5. **Clear scope:** you know which code is analyzed and which limitations remain uncovered.

### 5.1. Qualitative Priority Matrix

| Impact if True | Confidence | Fixability | Recommendation |
| --- | --- | --- | --- |
| High | High | High | Prioritize for early pilot; consider gating after verification |
| High | High | Low | Pilot and plan remediation; requires owner/resources |
| High | Low | High | Run advisory, collect samples, and improve model |
| High | Low | Low | Narrow scope, supplement with expert/review |
| Low | High | High | Can adopt after high-risk groups |
| Low | Low | Low | Do not put into gates yet |

Do not collapse everything into a falsely precise score. This matrix supports **transparent discussion** and recording reasons to adopt or defer.

### 5.2. Scoring Model When Comparing Many Candidates

Teams may use a 1–5 scale:

```text
Priority score =
  Impact × Confidence × Reachability × Fixability
  -----------------------------------------------
          Noise cost × Adoption cost
```

Where:

- **Impact:** consequence when the violation is real.
- **Confidence:** strength of evidence the rule can provide.
- **Reachability:** relevance to actively used code paths/entrypoints.
- **Fixability:** feasibility of fixing within the current architecture.
- **Noise cost:** cost of false positives and triage.
- **Adoption cost:** cost of configuration, runtime, integration, and maintenance.

This is only an **internal heuristic**, not a risk probability or standard formula. If any variable is 0, the result must not be treated as a scientific measure. Keep both qualitative rationale and actual data alongside the score.

## 6. Choosing the First Group: Small but Impactful

An initial rule group should typically combine:

- A few correctness rules with strong evidence.
- A security group matching actual data flows.
- A reliability group for commonly used resources or dangerous APIs.
- A small architecture group if the project has clear module boundaries.
- A very limited set of style/convention rules if it helps standardize reviews.

Example for a Java service handling requests, databases, and files:

| Initial Group | Example | Reason for Selection |
| --- | --- | --- |
| Correctness | Null dereference/unboxing with a path to use | Can cause runtime errors |
| Correctness | API misuse with clear consequences | Easy to produce localized findings |
| Reliability | Resource unclosed on exception path | Fits file/socket flows |
| Security | Request data reaching SQL sink without parameterization | Tied to trust boundary |
| Architecture | Web does not access persistence directly | If architecture already has clear layering |
| Style | A few auto-fixable, low-noise conventions | Builds shared baseline without overshadowing risks |

Not every project should enable all of these examples. If the code does not use files or lack the architectural boundaries above, pick another group.

### 6.1. Do Not Start with Hard-to-Act-On Rules

A deep interprocedural analysis rule may report thousands of complex data flows. If the team lacks triagers, source/sink models, or ways to verify exploitability, turning it on as a gate immediately can backfire.

You can start in **advisory mode** on a specific flow—such as upload endpoint -> path handling -> file API—and expand once modeling and triage stabilize.

## 7. Evaluating Confidence by Evidence Type

Confidence should not rely solely on high/medium/low labels displayed by the tool. Look at what supports the finding:

| Evidence | Example | Review Question |
| --- | --- | --- |
| **Syntactic structure** | Direct call to forbidden API | Is it the exact symbol/overload? |
| **Types and bytecode** | Dependency from domain to implementation | Is the import scope complete? |
| **Control path** | Null branch still reaches dereference | Is the path feasible? |
| **Data flow** | Uninitialized value reaches use site | Are aliases or assignments missed? |
| **Taint flow** | Request input reaches SQL execution | Are source/sink and sanitizer models right? |
| **Contract/annotation** | Nullable passed to non-null parameter | Are annotations accurate and respected? |
| **Pattern heuristic** | Method too long or suspiciously named | Is this a real bug or just a review signal? |

A finding with a source-to-sink path, location, and concrete condition is generally easier to verify than a warning based on a method name. Yet even a complete path requires inspecting sanitizers, reachability, and sink semantics.

### 7.1. Separating Confidence from Impact

- **High impact, low confidence:** do not ignore; investigate, narrow scope, or gather additional evidence.
- **Low impact, high confidence:** can be handled in batches or left as advisory.
- **High impact, high confidence:** strong candidate for a mandatory gate after piloting.
- **Low impact, low confidence:** typically should not consume initial triage budget.

Tool severities may rely on a generic rule taxonomy. The team should remap them to their own threat model and system, with documentation.

## 8. Measuring Noise Before Broad Adoption

A rule may catch several real bugs while simultaneously generating many false positives. You need to estimate **alert cost** before using it as a gate.

Useful metrics:

- Total findings per rule/module.
- Percentage of findings triaged.
- FP rate on reviewed samples.
- Number of findings sharing a root cause or call path.
- Mean time to verify a finding.
- Time to fix and regression-test.
- Rate of findings reappearing after fixes.
- Rate of new findings per change or per week.

### 8.1. Precision on Reviewed Samples

If ground truth is established for selected findings:

\[
Precision = \frac{TP}{TP+FP}
\]

For example, the team reviews 40 findings for a rule: 30 are true bugs and 10 are false positives.

\[
Precision = \frac{30}{40}=75\%
\]

This is precision **on the reviewed sample**, not the entire codebase if the selected sample is biased. If you only review severe or easy-to-verify findings, do not generalize directly.

### 8.2. Recall Is Harder to Measure in Legacy Code

Measuring recall requires knowing the number of true bugs missed. Complete ground truth for the entire codebase rarely exists. You can use:
- Labeled positive/negative fixture suites.
- Regression cases from confirmed incidents.
- Independent review of a sample module.
- Canary/negative tests for the rule.
- Comparison with another analysis method, without treating the second tool as an absolute oracle.

If FNs are unknown, report **recall unmeasured** instead of using discovered finding counts to guess.

### 8.3. Low Alert Count Does Not Mean a Good Rule

A rule may scan only one package, be disabled across most code, or fail to understand a framework. A low finding count can result from **low coverage**, not clean code.

Always examine finding counts alongside scope, rule configuration, completion status, and the number of modules actually analyzed.

## 9. Piloting on a Representative Sample

Do not select a pilot consisting solely of the cleanest or easiest-to-build module. Pick several modules representing real-world complexity.

A good sample might include:

- A critical business module.
- A module with heavy DB, HTTP, message queue, or filesystem integration.
- A module mixing old and new code.
- A module using specialized frameworks or annotation processors.
- A module with an owner ready to triage.
- A module with bug/incident history related to the chosen rule group.

### 9.1. Pilot Selection Matrix

| Criterion | Question |
| --- | --- |
| Criticality | Does the module sit on a core business flow? |
| Representativeness | Does it reflect real frameworks, coding styles, and dependencies? |
| Buildability | Can compilation/testing be reproduced in CI? |
| Owner | Who reads and acts on findings? |
| Isolation | Can results be separated by module and rule? |
| Safe experimentation | Can the analyzer be enabled without affecting deployment? |
| Learning value | Does the pilot test assumptions about rules/noise? |

Too small a pilot may fail to expose classpath or framework issues. Too large a pilot makes it hard to pinpoint causes when many findings appear. Choose **just representative enough and responsive**.

### 9.2. Do Not Pick a Pilot Just to Look Good

If you only pick well-tested modules with few dependencies and little legacy code, the team may make overly optimistic assessments. Document why each module was selected and which areas remain unrepresented.

## 10. Separating Rules by Group and Rollout Phase

A practical approach is building targeted **rule packs** and enabling them gradually.

| Pack | Typical Contents | Initial Mode |
| --- | --- | --- |
| Baseline correctness | Bug patterns with clear evidence, configured nullness | Advisory/triage |
| Security paths | Critical sources/sinks and API misuse | Advisory, dedicated review |
| Resource reliability | Leak/close/stream lifecycle | Advisory, then gate reliable rules |
| Architecture boundaries | Dependency direction/cycles | Gate for modules with stable boundaries |
| Type safety | Raw types, unchecked operations, unsafe casts | Advisory or gate on new code |
| Style conventions | Imports, naming, formatting | Auto-fix/batch, gate after standardization |
| Advanced analysis | Interprocedural, deep taint, symbolic paths | Separate pilot, monitor incomplete/noise |

You do not have to split into separate tools or jobs. What matters is being able to tell **which rule pack produced a finding, at what cost, and which gate decides**.

### 10.1. Do Not Lump Style and Security Under One Shared Threshold

If a variable-naming warning and a SQL injection finding both fail the build under an undifferentiated policy, the team may be forced to disable the entire gate when style produces too much noise.

Separating profiles or thresholds per group helps:
- Protect high-risk rules.
- Handle style in batches.
- Define appropriate owners.
- Adjust one group without weakening another.

## 11. Running Observe Mode Before Blocking Builds

Initially, run the analyzer and emit reports without necessarily blocking merges. The goal is to understand **finding distribution and evidence quality**.

In observe mode:

1. Pin tool versions and rule configurations.
2. Select pilot modules.
3. Run multiple times on the same revision to check reproducibility.
4. Collect reports by rule, module, and severity.
5. Review a sample of findings.
6. Label true positive, false positive, duplicate, accepted risk, or inconclusive.
7. Record causes of FP/FN and propose adjustments.
8. Estimate remediation budget.

### 11.1. Separate "Untriaged Finding" from "False Positive"

An unreviewed alert is not an FP. Do not bulk-mark the entire backlog as false positive just to keep a dashboard clean.

Suggested taxonomy:

| Status | Meaning |
| --- | --- |
| New | Not yet triaged |
| Confirmed | Evidence of violation exists |
| False positive | Does not violate the agreed specification |
| Accepted risk | Real or potentially real violation, accepted under control |
| Duplicate | Same root cause already recorded under another finding |
| Inconclusive | Insufficient data to conclude |
| Fixed | Fixed and verified |
| Suppressed | Exempted under a specific policy |

### 11.2. Reproducing Results

The same revision, JDK, tool version, and configuration should produce equivalent results per the tool's contract. If finding counts vary due to caching, concurrency, nondeterminism, or environment, investigate before using as a gate.

## 12. Baselining Legacy Debt: Controlled Freezing

A legacy project may already have many findings before enabling rules. A **baseline** records known debt to focus on new bugs or reduce debt on a schedule.

### 12.1. A Baseline Is Not a "License to Have Bugs"

A baseline is a comparison reference point. It does not prove old findings are safe, correct, or unexploitable. Every significant finding still needs an owner and a remediation plan.

### 12.2. Two Common Strategies

**Strategy A — New-Code Gate:**
- Record the baseline at a chosen revision.
- Block new findings by rule/threshold.
- Track legacy debt separately.
- Avoid fingerprint-changing refactors causing old findings to be miscounted or missed.

**Strategy B — Group-by-Group Backlog Reduction:**
- Choose one rule pack.
- Lock down finding counts and modules.
- Fix in reviewed batches.
- Update the baseline after evidence and approval.
- Do not refreeze all new findings automatically.

### 12.3. Baselines Require Owners and Change Rules

Record:
- Tool/rule versions.
- Revision used to create the baseline.
- Scope and exclusions.
- Fingerprints or finding identifiers.
- Reason for accepting debt.
- Owner and review milestone.
- How updates and diffs are checked.

If the baseline grows after every run without review, the quality gate gradually loses its purpose.

## 13. Prioritizing Fixes: Risk First, Volume Second

You should not always fix the rule with the highest finding count first. A style rule with 2,000 alerts may carry less risk than a single finding with a path to a security sink on a critical endpoint.

A triage order to consider:

1. Security violations with clear evidence on sensitive data flows.
2. Correctness bugs that can cause crashes, corruption, or data loss.
3. Resource/concurrency issues likely to impact production.
4. Architectural dependencies hindering change or creating severe coupling.
5. Type safety/API misuse issues.
6. Maintainability and style in batches.

This is a reference order; your system's threat model, incident history, and exposure can change the ordering.

### 13.1. Evaluating a Specific Finding

For each finding, ask:

- Can it be reproduced or can a witness be constructed?
- Is the code path called in production?
- Can inputs be controlled externally?
- Are there guards, sanitizers, or contracts missed by the analyzer?
- What are the possible consequences?
- Does the fix affect APIs, data, or transactions?
- Are tests sufficient to verify after fixing?

### 13.2. Estimating Remediation Cost

Cost is not just lines changed. A finding may require:
- Multi-module refactoring.
- Schema migration.
- Public API changes.
- Adding tests and observability.
- Coordinating with dependency-owning teams.
- Rollout or compatibility planning.

Record estimates by tier (small/medium/large or person-days) and refine after the pilot. Never assume one finding equals one small commit.

## 14. When to Enable Mandatory Gates?

Not every rule should block merges on day one. A rule can transition through three levels:

- **Observe:** emit reports only, no build impact.
- **Advisory:** require triage/review but may not block.
- **Enforce:** new findings exceeding threshold fail the build/PR.

### 14.1. Criteria for Moving to Enforce

Before enabling a gate, ensure:

- Clear rule specification with positive/negative test fixtures.
- FP rate on reviewed samples within the team's acceptable level.
- Owners and finding-handling workflow.
- Verified scope and analysis completeness.
- Stable baseline if using a new-code gate.
- Build fails for the right reason.
- PR required check actually prevents merging per policy.
- Narrow, auditable exception/suppression handling.
- Developer documentation on how to read findings.

### 14.2. Do Not Set Thresholds Just to Hit Dashboard Targets

If a team is asked to "cut warnings by 50% this month," developers may raise thresholds, suppress in bulk, or turn off rules. Numbers drop, yet quality may not improve.

Tie goals to **real findings fixed, new risks prevented, and triage time**, while monitoring config changes to detect artificial alert reductions.

## 15. Organizing Ownership So Alerts Are Acted Upon

A rule pack should have accountable individuals:

| Role | Responsibility |
| --- | --- |
| Rule owner | Specification, config, fixtures, and version changes |
| Module owner | Triaging findings within the module |
| Security reviewer | Assessing sources/sinks, exploitability, and accepted risk |
| CI/platform owner | Build tasks, reports, required checks, runners |
| Tech lead/architect | Decisions on boundaries and architectural exceptions |
| Fixing developer | Refactoring, testing, and providing evidence |

On small teams, one person may wear several hats. However, **accountability must be explicit** so findings do not sit in a dashboard with nobody claiming them.

### 15.1. Routing by Module and Rule

- Attach CODEOWNERS or an appropriate routing mechanism.
- Include the rule ID in tickets/PRs.
- Avoid dumping a single thousand-line report file.
- Group findings sharing a root cause while retaining links to each location.
- Define triage SLAs by severity/risk.

### 15.2. Do Not Let Suppressions Replace Ownership

A suppression requires a reason, scope, owner, and review date. If the same rule is repeatedly suppressed across multiple modules, the issue may lie in the rule model or architecture rather than individual developers.

## 16. Handling False Positives Systematically

False positives erode trust. The right response is identifying the root cause and fixing it at the appropriate layer.

### 16.1. Categorizing Causes

| Cause | Example | Remediation |
| --- | --- | --- |
| Wrong scope | Generated/test code scanned as production | Adjust source scope |
| Missing symbol resolution | Framework API fails to resolve | Add classpath/models |
| Overly coarse dataflow | Fails to understand guards or aliases | Improve analysis or narrow claims |
| Wrong source/sink model | Treats validated input as tainted or vice versa | Fix model and test |
| Unclear contract | Inconsistent nullness annotations | Standardize contracts |
| Overly broad rule | Convention mismatches architecture | Narrow predicate |
| Duplicate findings | One root cause generates multiple alerts | Group by cause without deleting evidence |

### 16.2. Fix the Rule Before Adding Broad Suppressions

If a common valid pattern gets flagged:
1. Create a minimal fixture.
2. Record the expected result.
3. Identify the model/logic causing the finding.
4. Fix the rule or config with justification.
5. Run the regression suite.
6. Verify a similar violating fixture is still caught.
7. Only use suppressions for isolated cases that cannot be reasonably modeled.

### 16.3. False Positive and Accepted Risk Are Different

- **False positive:** the violation claim is wrong per specification.
- **Accepted risk:** the finding may be true, yet an authorized person temporarily accepts it.
- **Inconclusive:** insufficient evidence.
- **Suppressed:** policy hides or does not gate the finding.

Do not change labels just to shrink the backlog.

## 17. Handling False Negatives and Coverage Gaps

False negatives are usually harder to spot because there is no finding to triage. They can be uncovered via:

- Regression fixtures from known bugs/incidents.
- Canary violations in a sandbox.
- Manual review of a sample of in-scope code.
- Checking rules on indirect paths, aliases, and exceptional paths.
- Comparing with another tool or method.
- Monitoring production incidents falling into active rule categories.

### 17.1. Do Not Infer Zero Defects from Zero Findings

A module may have zero findings because:
- The rule does not match the package/API.
- The analyzer was skipped.
- The source set was not imported.
- Missing dependencies or timeouts occurred.
- Findings were baselined/suppressed.
- Models do not yet understand the framework or reflection.
- The module genuinely has no violations of that property.

Reports must record **analysis status**, scope, and limitations.

### 17.2. Controlled Canary Testing

For architecture rules, you can introduce a forbidden dependency in a fixture. For style rules, a wildcard import. For nullness rules, an unguarded path in a fixture. For security, use only a safe, non-deployable fixture aligned with an approved source/sink model.

Verify that:
- The analyzer detects the right rule/location.
- Build/CI fails if policy requires.
- Reverting the canary returns results to normal.
- The canary never leaks into production artifacts.

A canary only proves the tested rule/pipeline path, not the entire rule pack.

## 18. Integrating Rules into IDE, Maven/Gradle, and CI by Maturity Level

### 18.1. IDE

Early stage:
- Share the same rule profile/version as CI.
- Show findings right at the file and line.
- Allow developers to run the analyzer on the module they are editing.
- Teach how to distinguish new findings, baselines, and suppressions.
- Do not force IDE and CI to use two different configurations without explanation.

Early IDE feedback lowers fix cost; however, **CI remains the central verification point** because a developer's machine may lack modules, profiles, or dependencies.

### 18.2. Maven

Analyzers are commonly integrated via plugins/goals or compiler integration. When configuring:
- Identify the plugin and version.
- Choose the appropriate goal and phase.
- Ensure compilation precedes tools requiring bytecode.
- Configure source/test/generated scope.
- Pin rulesets and properties.
- Archive reports as build artifacts.
- Verify exit codes per policy.

`mvn verify` only runs goals bound/invoked under the actual configuration; it does not automatically turn on all static analyzers.

### 18.3. Gradle

Verify analyzer tasks:
- Are they declared and configured?
- Are they in the task graph of the CI command?
- Do they run on the right source sets/modules?
- Are they skipped by `onlyIf`, exclusions, or skip flags?
- Do they have the module's proper dependencies/bytecode?

Inspect the task graph and logs; do not infer from `gradle test` succeeding that static analysis ran.

### 18.4. CI and Quality Gates

A rule pack can be split into:
- Correctness/reliability job.
- Security job.
- Architecture job.
- Style/conventions job.

Splitting jobs depends on runtime and governance; what matters is that **one noisy group must not weaken another high-risk group**.

When enabling required checks, test:
- A new finding matching the rule fails the job.
- Unrun/incomplete jobs behave per policy.
- PRs modifying only analyzer configuration.
- Reverting the finding yields a clean re-run.
- Out-of-scope suppressions do not hide other findings.

## 19. Measuring Effectiveness After Rollout

Do not report only closed-finding counts. A useful program measures **quality, risk, speed, and maintainability**.

### 19.1. Suggested Metric Groups

| Group | Metric | Interpretation |
| --- | --- | --- |
| Adoption | Modules/rule packs enabled | Tracks rollout scope |
| Completeness | Module scans completed | Distinguishes pass from incomplete |
| Signal quality | Precision on reviewed samples | Tracks noise level |
| Triage | Time from finding to classification | Tracks operational cost |
| Remediation | Time from confirmed to fixed | Tracks fix capacity |
| Prevention | New findings blocked before merge | Shows gate effectiveness |
| Debt | Backlog by severity/age/owner | Tracks legacy debt |
| Regression | Findings reappearing after fix | Evaluates tests and enforcement |
| Risk outcome | Incidents/bugs in rule categories | Tracks trends without hasty causal attribution |

### 19.2. Metrics Need Denominators

"Closed 100 findings" tells little without total backlog, severity, and duplicate counts. Similarly:
- Precision needs the number of reviewed findings.
- Triage rate needs total in-scope findings.
- Module completion rate needs the list of planned modules.
- Fix rate needs confirmed findings assigned for remediation.

Specify measurement timeframe, denominators, exclusions, and classification methods.

### 19.3. Avoid Metrics That Incentivize Gaming

If rewarded by number of findings closed, teams may pick easy fixes and skip dangerous ones. If rewarded by warning reductions, rules may be turned off.

Use a balanced set of metrics: **risks addressed, new bugs prevented, signal quality, triage time, and analysis completeness**.

## 20. Suggested Rollout Roadmap

A practical roadmap can be divided into five phases. Exact duration depends on codebase size and resources.

```mermaid
flowchart TD
    A["1. Inventory and select risks"] --> B["2. Pilot on representative modules"]
    B --> C["3. Triage, tune, and baseline"]
    C --> D["4. Gate high-confidence new bugs"]
    D --> E["5. Expand packs and coverage"]
    E --> F["Measure, review, and iterate"]
    F --> A
```

### Phase 1 — Inventory and Risk Selection

- List modules, JDKs, build systems, frameworks, and owners.
- Identify critical business flows/assets.
- Choose rule groups with appropriate impact and confidence.
- Agree on measurement methods and triagers.

### Phase 2 — Pilot

- Select representative modules.
- Pin tools/configs.
- Run in observe mode.
- Review sample findings.
- Check canaries and completeness.
- Record runtime and triage costs.

### Phase 3 — Tune and Baseline

- Fix rule models or scope with evidence.
- Handle FPs/duplicates.
- Record legacy finding baseline.
- Define accepted risks and owners.
- Maintain regression fixtures.

### Phase 4 — Enforce High-Confidence New Findings

- Pick rules that are tested and cleanly triaged.
- Block new findings by severity/policy.
- Protect required checks.
- Provide developer guides and an exception workflow.
- Monitor false greens/incompletes.

### Phase 5 — Deliberate Expansion

- Add modules or rule packs based on risk.
- Expand scope only when owners and remediation capacity exist.
- Evaluate advanced rules separately.
- Review baselines and suppressions.
- Measure results before adding the next group.

You do not need to wait for the entire legacy backlog to hit zero before blocking new bugs. Nor should you expand scope just to hit a coverage number if triage quality cannot keep up.

## 21. Practical Scenario: Selecting Rule Packs for a Legacy Java Monolith

Suppose a monolith has:
- Modules `web`, `order`, `payment`, `reporting`, `legacy-import`.
- Java 11, multi-module Maven.
- Several endpoints receiving external data.
- JDBC/JPA, file imports, and scheduled jobs.
- 12 years of history, many missing tests, and some modules with sparse ownership.

### 21.1. Candidate List

| Candidate | Impact | Expected Confidence | Fixability | Pilot Decision |
| --- | --- | --- | --- | --- |
| Direct SQL string construction | High | Medium/high if scope is clear | Medium | Security pilot on `web` and `order` |
| Resource leaks in import | High | High on simple paths, check ownership | Medium | Pilot `legacy-import` |
| Null dereference | Medium/high | Depends on nullness model | Medium/low | Observe on `payment` |
| Dependency cycles | Medium | High if package boundaries are clear | Medium | Pilot `order`/`payment` |
| Naming convention | Low | High | High/auto-fix | Do not gate immediately |
| Complexity threshold | Low/medium | Clear metric, yet FPs on maintainability meaning | Low/medium | Report first, do not block |
| Repo-wide interprocedural taint | High | Unknown | Low if models missing | Do not enable repo-wide gate immediately |

### 21.2. Rollout Decisions

Initial choices might include:
- Resource lifecycle for `legacy-import`.
- Architecture dependencies between `order` and `payment`.
- Security source-to-sink on identified endpoint/SQL paths.
- Nullness advisory on `payment` to understand annotation quality and noise.

Style and complexity remain report-only or handled in batches. Repo-wide taint needs a separate pilot once source/sink models and reviewers are ready.

### 21.3. Post-Pilot Criteria

- Every finding is classified, not merely counted.
- Positive/negative cases for each rule pass accurately.
- CI scans complete on committed modules.
- Security findings carry sufficient path and context for review.
- Backlog has assigned owners.
- Verified one canary fail and one revert pass.
- Estimates exist for fix time and needed regression tests.

If a rule generates many FPs due to an unmodeled framework, do not expand it across the entire repo. Add models or narrow claims, then re-run the pilot.

## 22. Managing Rule Pack Changes by Version

A rule pack is part of the build contract. When making changes:
- Store configurations in version control.
- Pin corresponding tool versions and JDKs.
- Keep a changelog: rules added/removed/severity changed.
- Run the fixture suite before rollout.
- Compare reports on the same revision to separate code changes from config changes.
- Review baseline fingerprints.
- Notify affected owners.

### 22.1. Upgrading Tool Versions Can Change Results

A new version may:
- Add rules.
- Fix detectors.
- Change parsers or bytecode support.
- Change severities/messages.
- Reduce false positives.
- Generate new findings or cause old ones to disappear.

Do not upgrade the tool, change the profile, and refactor code in the same large change if you need to know why results changed.

### 22.2. Evaluating Report Diffs

Use the same source commit and run both old and new configurations. Classify:
- New findings from new rules.
- New findings from improved detectors.
- Disappeared findings from fixes.
- Disappeared findings from removed rules/scope changes.
- Changed fingerprints from renames/refactors.

Report diffs should be reviewed as part of an analyzer upgrade.

## 23. When Should a Rule Group Be Deferred?

Deferring does not mean ignoring forever. Defer when:

- No owner exists for triage.
- The tool cannot analyze a key framework.
- Classpath/build is not reproducible.
- FPs are too high with no clear path to reduce them.
- Fixes require broad unplanned migrations.
- Rules lack fixtures or findings cannot be explained.
- The analyzer runs unstably or frequently ends incomplete.
- Gates cannot block merges per policy yet.
- Data sources/sinks or the threat model are not yet defined.

Every deferral decision should record:
- Reason.
- Remaining risk.
- Affected scope.
- Accountable owner.
- Re-entry conditions.
- Review date or trigger event.

Do not turn "deferred" into an indefinite, unmonitored suppression.

## 24. Worked Exercises

### Exercise 1 — Choosing Among Multiple Rules

A project has 3,000 naming alerts, 14 resource leak alerts with clear paths, and 2 SQL injection alerts on public endpoints.

**Task:** Propose a triage order.

**Suggested answer:** Verify the two SQL injection findings first because impact and exposure can be high; next resource leaks with path evidence; naming can be handled in batch/auto-fix. Review severity, exploitability, production reachability, and owners before finalizing.

### Exercise 2 — Coverage Increases While Value Drops

After enabling 200 more rules, module scan coverage rises from 60% to 100%, yet CI generates thousands of duplicate alerts.

**Task:** What should be done before enabling a gate?

**Suggested answer:** Group by rule/root cause, review FP/duplicate samples, check scope and completeness, split rule packs, tune models, and measure triage cost. Do not gate everything based on the new rule count.

### Exercise 3 — High-Impact, Low-Confidence Rule

A taint analyzer reports a data path from request to SQL yet lacks a model for an internal validation helper.

**Task:** Should the rule be dropped or gated immediately?

**Suggested answer:** Keep it in advisory/pilot, verify the helper and source/sink semantics, and add models/fixtures. High impact warrants investigation, while low confidence is unsuitable for broad merge blocking without evidence.

### Exercise 4 — High-Confidence Style Rule

Checkstyle reports wildcard imports across multiple modules; quick-fix replaces them with explicit imports and compilation/tests pass.

**Task:** Can it be gated immediately?

**Suggested answer:** It may be a good candidate after verifying config/scope, handling the baseline, and testing an end-to-end canary. Still confirm the team's import convention and whether generated/test sources are in scope.

### Exercise 5 — Baseline Grows After a Version Upgrade

Upgrading SpotBugs increases findings by 20%. The team plans to refreeze everything to make the build green.

**Task:** What needs to be reviewed?

**Suggested answer:** Run old and new versions on the same revision, identify new rules/findings, inspect FP/FNs and risk levels, review the baseline diff, and do not auto-accept all findings. If new findings are real bugs, fix them or create owned accepted risks.

### Exercise 6 — No Owner

A legacy module has no remaining maintainers, and the analyzer finds many correctness issues.

**Task:** Should a gate be enabled for that module?

**Suggested answer:** Do not block merges yet if nobody can triage/fix and it blocks other teams from developing. Assign an owner, assess risks, prioritize critical findings, and set a governance plan; keep it report-only meanwhile.

### Exercise 7 — Duplicate Findings

A source-to-sink path produces 40 findings across 40 call sites sharing a single unsafe helper.

**Task:** How should the backlog be measured?

**Suggested answer:** Retain evidence per call site, yet group the root cause as a remediation item, recording affected paths/call sites and the helper owner. Do not count them as 40 independent bugs if a single fix addresses the shared cause.

### Exercise 8 — Zero Findings

A module is scanned and produces zero findings.

**Task:** Can you declare the module free of bugs for that rule group?

**Suggested answer:** You can only say zero findings were reported for the completed rules/scope/version. Check enabled rules, module coverage, exclusions, missing dependencies, timeouts, baselines, and canaries. Do not infer zero defects.

### Exercise 9 — Security Gate and Style Gate

Style warnings fail CI in bulk, and the team wants to turn off all static analysis, including security rules.

**Task:** What is a better configuration solution?

**Suggested answer:** Separate rule packs/jobs/thresholds so style is handled independently; keep verified security gates. Never let noise from one group weaken another high-risk group.

### Exercise 10 — Choosing a Representative Pilot

The team picks the easiest-to-build module, which lacks databases, files, or framework annotations used elsewhere.

**Task:** What is the limit of the pilot's conclusions?

**Suggested answer:** The pilot only proves the analyzer runs on that simple module. Do not extrapolate source/sink, resource, classpath, or framework models to other modules. Pick additional representative modules and state uncovered areas explicitly.

### Exercise 11 — High Severity Yet Unreachable Path

A rule flags a critical issue in a method with no known production callers.

**Task:** Should its severity be lowered?

**Suggested answer:** Do not rush to lower it. Separate potential impact from reachability; inspect reflection, framework entrypoints, plugins, and public APIs. It may be marked inconclusive or accepted risk with evidence, without altering detector logic just to silence the alert.

### Exercise 12 — Gate Fails Open When Scanner Is Incomplete

A CI job turns green because a wrapper script ignores the scanner timeout exit code.

**Task:** What needs to be fixed?

**Suggested answer:** Propagate errors/analysis status, distinguish incomplete from zero findings, apply fail/approval rules per policy, and add a sandbox scanner-failure canary. Gates must never treat timeouts as passes.

### Exercise 13 — Rule Removal Makes Findings Vanish

A rule is removed from the profile and the total finding dashboard drops by 30%.

**Task:** Which metrics prevent misinterpretation?

**Suggested answer:** Track enabled rule counts, rule changelogs, scope, report diffs on the same revision, findings per rule, and removal reasons. Finding drops from removing rules are not remediation.

### Exercise 14 — Prioritizing by Fix Cost

An architecture cycle finding requires a major refactor; a null dereference is a small fix on a rare path.

**Task:** Should you always pick the cheaper fix?

**Suggested answer:** Cost is one criterion, not the only one. Consider impact, reachability, likelihood, owner, regression risk, and long-term benefit. You can address the null issue early while planning the cycle refactor.

## 25. Legacy Project Rule-Selection Checklist

- [ ] Listed modules, Java versions, build systems, frameworks, and owners.
- [ ] Identified high-risk business flows/assets.
- [ ] Each rule group has a clear property, not just a tool name.
- [ ] Know whether the analyzer uses source, AST, bytecode, CFG, dataflow, or taint.
- [ ] Checked that rules support relevant frameworks, annotations, and generated code.
- [ ] Estimated impact, confidence, noise, fixability, and adoption cost.
- [ ] Picked a representative, owned pilot with a reproducible build.
- [ ] Ran observe mode before enforcing.
- [ ] Reviewed findings as true positive, false positive, duplicate, accepted risk, or inconclusive.
- [ ] Reported precision/recall only when samples and ground truth are clear.
- [ ] Baseline includes revision, scope, owner, and update policy.
- [ ] Style noise cannot disable security/correctness gates.
- [ ] Regression fixtures and canaries exist for critical rules.
- [ ] Incomplete analysis is never treated as zero findings.
- [ ] CI actually runs the right tasks, modules, and configs, and propagates exit codes.
- [ ] Required checks are verified if policy claims to block merges.
- [ ] Owners and appropriate triage SLAs are assigned for findings.
- [ ] Balanced metrics cover adoption, signal quality, remediation, and risk outcomes.
- [ ] Every deferred group has a reason, owner, and re-review trigger.
- [ ] Coverage expansion follows pilot results rather than rule-count targets.

## 26. Summary

1. **Choose rules by risk and actionability, not sheer rule count or raw coverage.** A small, trustworthy, owned group usually delivers value earlier than a large, noisy profile.
2. **Inventory before enabling:** know the property, analysis model, scope, confidence, noise, fixability, and operational cost of each rule pack.
3. **Separate impact from confidence.** High-impact findings lacking sufficient evidence should be investigated in a pilot, neither ignored nor immediately used to block merges broadly.
4. **Run observe/pilot before enforcing.** Choose representative modules, review FPs/FNs, verify completeness, and measure triage cost.
5. **A baseline only records legacy debt.** It does not prove findings are safe; updates require owners and reviews.
6. **Separate rule packs and thresholds.** Style, architecture, correctness, reliability, and security have different noise costs, impact levels, and owners.
7. **Gates should block only when detectors, scope, build status, and required checks are verified.** Incomplete analysis is not zero findings.
8. **Measure outcomes by risks addressed, new bugs prevented, signal quality, and resolution time**, not closed-alert counts alone.
9. **Expand based on evidence.** Every added module or rule group needs a rationale, pilot, owner, success criteria, and rollback path if noise spikes.

The most useful question before enabling another rule group is: **"Which asset does this group protect, does the analyzer have enough evidence to detect it in our codebase, who will act on findings, and how will we know it truly reduced risk?"** Once answered, increasing coverage becomes a targeted, sustainable decision rather than a race to turn on more rules.
