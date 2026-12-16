# Assessing Impact When Changing Analyzers or Quality Profiles

Continuous inspection results can change even when source code does not. A new analyzer version may fix detection bugs, add rules, alter syntax parsing, or improve location mapping. A new Quality Profile may enable/disable rules, change severities, or modify parameters. If teams look only at finding counts before and after an upgrade, they may mistake tool changes for code quality changes.

Impact assessment is the controlled comparison process used to determine how changing an analyzer or quality profile affects findings, metrics, runtime, compatibility, and Quality Gates. The goal is to understand the causes of differences, predict developer/PR impact, and deploy changes in a traceable, controlled, and reversible manner.

A key principle is comparing two configurations on the exact same source revision under equivalent analysis conditions. If commits, dependencies, build outputs, exclusions, or baselines also change, results mix multiple causes and become hard to interpret. A solid upgrade records both old and new configurations, input data, reports, deltas, and approval decisions.

## 1. Distinguishing Analyzers and Quality Profiles

These two components are related but impact results in different ways.

An **Analyzer** is the engine or analysis suite executing on source/build artifacts. It may include parsers, semantic engines, language plugins, rule implementations, dependency resolvers, and report exporters. Upgrading an analyzer can change language, framework, bytecode, symbol, data-flow, fingerprint, or finding-location resolution capabilities.

A **Quality Profile** is a selected and configured set of rules applied to a language or project scope. A profile typically determines which rules are active, which severities or parameters are used, and may inherit settings from another profile. Changing a profile can alter finding counts and types even while the engine stays unchanged.

Other configurations can also influence results:

- Exclusions/inclusions by file, directory, test code, or generated code.
- Source roots, binaries, dependency classpaths, and module mappings.
- Branch/PR settings and how new-code baselines are determined.
- Scanner properties, report import settings, and rule parameters.
- Quality Gate conditions and severity mappings.
- Suppressions, accepted issues, and persisted finding states.

When investigating changed results, identify which component was actually modified. Do not label every change a "scanner upgrade" if profiles, exclusions, and gates changed at the same time.

## 2. Why Can the Same Source Produce Different Results?

A new analyzer can:

- Detect additional cases previously missed by the parser or rule.
- Stop reporting a false positive due to a fixed rule bug.
- Change how types, annotations, generics, lambdas, or framework APIs are understood.
- Improve data-flow/taint analysis and uncover new execution paths.
- Fix file, line, symbol, or module mapping bugs.
- Alter fingerprints so old findings appear as new or updated findings.
- Change report schemas or metadata so the import step behaves differently.
- Increase or decrease runtime, memory usage, or build metadata requirements.

A new Quality Profile can:

- Enable new rules or disable old ones.
- Change rule severities.
- Change rule thresholds or parameters.
- Change inheritance from a parent profile.
- Change configuration by language or module.
- Change which rules apply to production, test, or generated code.

Quality Gates can also yield different outcomes if conditions or baselines change, even when findings remain identical. Therefore, separate "analyzer delta", "profile delta", "metric/baseline delta", and "gate delta".

## 3. Categorizing Impact Dimensions to Evaluate

Do not compare only total finding counts. Evaluate across multiple dimensions:

| Impact dimension | What to compare | Questions to answer |
|---|---|---|
| Finding count | Total and unique findings by module/rule/severity | Is there an abnormal increase or decrease? |
| Finding identity | New, unchanged, updated, absent, duplicate | Is it a new issue or changed fingerprint/mapping? |
| Rule coverage | Active, inactive, added, removed rules | Did inspection coverage change? |
| Severity | Old/new severity levels and mappings | Were any findings upgraded or downgraded? |
| Metrics | Coverage, duplication, complexity, debt estimate | Did definitions or denominators change? |
| Quality Gate | Pass/fail conditions and new-code scope | Which PRs/releases are affected? |
| Accuracy | False positives, known missed findings, sample precision | Is detection quality better or just noisier? |
| Compatibility | Languages, frameworks, builds, report schemas | Are any modules failing to analyze? |
| Performance | Runtime, memory, report size | Does the pipeline exceed time or resource limits? |
| Developer workflow | Annotations, quick fixes, rule links, IDE/PR behavior | Does feedback change or introduce noise? |

A change is considered an improvement only when the team understands both its benefits and its costs. For instance, a new analyzer finding more security issues improves coverage, but if it breaks line mapping or creates thousands of false positives, address those issues before enabling the gate.

## 4. Setting Up a Controlled Comparison

To isolate causes, run the old and new configurations on the exact same commit.

### Pinning Inputs

Record and hold constant:

- Repository and commit SHA.
- Branch/ref and baseline reference.
- Source files and generated sources.
- Build outputs, bytecode, and dependency classpath if required by the analyzer.
- JDK/runtime, OS/container, and architecture.
- Build tool, plugin, and dependency versions.
- Scanner properties, exclusions, and source roots.
- Rule profile, rule parameters, and Quality Gate version.
- Report format and importer version.

If the analyzer requires a build, use the same build artifacts for both analyses when compatible. If separate builds are necessary due to analyzer or plugin versions, document the differences and verify that build outputs are equivalent.

### Generating Two Result Sets

- **Run A:** current analyzer/profile (old configuration).
- **Run B:** proposed analyzer/profile (new configuration).

Each run needs its own ID, timestamp, tool/profile version, commit SHA, and raw report. Never overwrite report A when running B.

### Checking Stability

When possible, repeat the same configuration on the same commit to check whether the pipeline itself yields deterministic results. If findings shift under identical configurations due to nondeterminism, caching, dependency resolution, or report ordering, resolve that instability before interpreting deltas between A and B.

### Workflow Diagram

```mermaid
flowchart TD
    A[Select fixed commit and baseline] --> B[Snapshot config A: current analyzer/profile]
    A --> C[Snapshot config B: proposed analyzer/profile]
    B --> D[Run analysis A and save raw report]
    C --> E[Run analysis B and save raw report]
    D --> F[Normalize findings and metrics]
    E --> F
    F --> G[Compare deltas by rule/module/severity]
    G --> H[Review samples of new, absent, and updated findings]
    H --> I[Evaluate Quality Gate, performance, and compatibility]
    I --> J[Approve, roll out, or roll back]
```

## 5. Documenting the Change Before Running

A change record should capture:

| Field | Content |
|---|---|
| Change ID | Identifier of the change request |
| Scope | Applicable repository, module, language, and branches |
| Current analyzer | Current name, version, plugin, and runtime |
| Proposed analyzer | Proposed version/plugin/runtime |
| Current profile | Current profile ID/version and rule set |
| Proposed profile | Proposed profile ID/version and rule/parameter changes |
| Source revision | Commit used for comparison |
| Baseline | Reference/new-code definition |
| Expected benefit | Reason for upgrade or profile change |
| Known risks | Compatibility, finding delta, false positives, performance |
| Validation plan | PoC, testing, report comparison, and gate simulation |
| Rollback plan | How to restore previous version/profile/gate |
| Owners/approvers | Requester, reviewers, and quality owner |

Illustrative YAML template:

```yaml
change:
  id: QCFG-2026-014
  scope: payment-service
  source_revision: "<commit-sha>"
  analyzer:
    current: "<current-version>"
    proposed: "<proposed-version>"
  quality_profile:
    current: "payments-java-v4"
    proposed: "payments-java-v5"
  expected_benefit:
    - "Improve detection of untrusted data flows"
  validation:
    same_commit_comparison: true
    review_new_findings: true
    simulate_quality_gate: true
  rollback:
    previous_configuration: "<config-reference>"
```

This is an illustrative internal structure, not a mandatory analyzer schema. Replace placeholders with actual data in the change record.

## 6. Comparing Findings by Identity, Not Just Count

When an analyzer or rule changes, fingerprints may change. An old finding might appear under a new ID; a new finding might be a real issue or merely a mapping difference. Normalize results before calculating deltas.

Fields to use for reconciliation:

- Repository/module and relative path.
- Original rule ID and rule family mapping.
- Symbol or code region.
- Native fingerprint and canonical identity if available.
- Message and related locations.
- Commit, run ID, and baseline state.
- Original severity and mapped severity.

Do not rely on message text or line number alone to conclude two findings differ. Conversely, do not merge findings solely because they share a file and rule family if two independent occurrences exist.

### Classifying Deltas

| Delta | Meaning | Handling |
|---|---|---|
| New | Appears only in config B | Review whether it is a new detection, new rule, or fingerprint change |
| Resolved/Absent | Present in A but absent in B | Check if rule was disabled, scope/exclusions changed, or detector fixed a false positive |
| Unchanged | Same issue appears in both | Preserve identity link and status |
| Updated | Finding remains but severity, message, location, or evidence changed | Review impact and mapping |
| Split | One old finding became multiple new findings | Check rule precision and independent occurrences |
| Merged | Multiple old findings combined into one finding | Check deduplication; avoid hiding independent issues |
| Not analyzed | No result because module/file was not analyzed | Flag missing data; do not treat as resolved |

`Absent` does not equal `Fixed`. If a rule is disabled or a file is dropped from scope, the finding disappears from the report while the underlying issue remains in source code. Retain the cause of disappearance in the delta report.

## 7. Analyzing Quality Profile Changes

Profile changes generally yield more predictable deltas if rule changes are clearly listed. Generate a diff list between the two profiles.

### Newly Enabled Rules

For each newly active rule:

- What condition does the rule check and why is it added?
- Does it apply to production, test, or generated code?
- What are its default severity and parameters?
- Are there new findings on current code?
- What is the false positive rate on a representative sample?
- Are remediation guidance and examples clear enough?
- Should the rule run in observe mode before gating?

### Disabled or Removed Rules

When a rule is disabled, old findings may disappear from results. Record why:

- Does the rule duplicate another rule?
- Is the rule no longer supported?
- Is the false positive rate too high?
- Is the rule unsuitable for the framework or codebase?
- Does the change apply only to a specific scope?

Do not delete finding history or treat disabling a rule as remediation. If replaced, store the mapping to the new rule and identify old findings requiring continued tracking.

### Severity or Parameter Changes

Increasing severity can fail a Quality Gate even if finding counts stay the same. Changing thresholds can push findings above or below reporting limits. Simulate results before applying and determine whether owners need notification.

### Profile Inheritance

If a profile inherits from a parent profile, parent changes can affect multiple projects. Impact assessment must include child profiles, modules, and active languages—not just one project's direct config file.

## 8. Analyzing Analyzer Engine Changes

Upgrading an analyzer can alter both rule behavior and source parsing capabilities. Beyond reading release notes, test against a representative codebase.

### Compatibility

- Are language versions and syntax supported?
- Are JDK/compiler or bytecode versions compatible?
- Are frameworks and annotation processors recognized properly?
- Are source roots, test roots, generated code, and multi-module setups mapped accurately?
- Does the analyzer require different binaries or dependency classpaths than before?
- Is the report schema/exporter compatible with importers and dashboards?
- Are there API, plugin, or license changes?

### Analysis Logic Changes

A new analyzer may change parsers, symbol resolution, data-flow analysis, taint propagation, rule implementations, or suppression handling. Read release and migration notes to spot changes affecting critical modules.

### Performance and Resources

Measure wall-clock time, CPU, memory, report size, and timeout rates on the same runner. If runtime grows, break down by module and rule to see whether cost stems from parsing, semantic analysis, networking, or report uploads.

Do not judge performance from a single run if runner variance is high. Run multiple times under identical conditions and compare median/p95 as appropriate for pipeline scale.

## 9. Assessing Impact on Metrics

Metrics are comparable only when definitions, scope, and denominators match.

### Coverage

Coverage may shift due to:

- Changes in instrumentation or source/class mapping.
- Changes in test discovery or execution.
- Generated/test code entering or leaving scope.
- Branch/line counters computed differently.
- Changes in report paths or import behavior.

If an analyzer upgrade did not touch the coverage producer yet dashboard coverage changes, inspect the importer, scope, and mapping before concluding test quality shifted. Compare raw JaCoCo/LCOV reports independently of imported dashboard values.

### Duplication

Duplication may shift due to tokenization, minimum block size, language parsers, exclusions, or generated-code handling. Document definitions and thresholds. Do not treat lower duplication as an improvement if the new scanner simply skips files or narrows scope.

### Complexity

Cyclomatic, cognitive, or other metrics may have specific calculation rules. If an analyzer alters how branches, lambdas, exceptions, or language constructs are counted, before/after numbers may no longer be comparable. Record tool versions and metric definitions next to snapshots.

### Technical Debt Estimate

Remediation effort or debt ratios can shift when rule effort models, severity mappings, or active rule sets change. Do not interpret this delta as the team adding or paying off debt when source code did not change.

## 10. Separating Tool Deltas from Source Code Deltas

This is the most critical principle when reporting impact.

| Experiment | Source revision | Analyzer/profile | Purpose |
|---|---|---|---|
| A | Fixed commit | Current configuration | Comparison baseline |
| B | Same commit | Proposed configuration | Measure impact of configuration change |
| C (if needed) | New commit | Current configuration | Measure independent source impact |
| D (if needed) | New commit | Proposed configuration | Observe interaction between source and config |

Do not compare A against D to judge analyzer impact, because both source and configuration changed. If interaction analysis is needed, evaluate all four results and document them explicitly.

### Example

Suppose:

- A: 120 findings on commit `abc123` with analyzer 5.2 / profile v4.
- B: 137 findings on the same commit `abc123` with analyzer 5.4 / profile v4.
- C: 128 findings on commit `def456` with analyzer 5.2 / profile v4.
- D: 145 findings on commit `def456` with analyzer 5.4 / profile v4.

The A→B difference is the analyzer impact under fixed conditions. The A→C difference is the source impact under the old configuration. D checks the combined effect. Figures are meaningful only after deduplication and verifying full scope/import completeness.

## 11. Reviewing New and Absent Findings

An entire delta cannot be reviewed via totals alone. Group and sample findings by risk.

### New Findings

For findings appearing in B:

- Inspect the code path and rule evidence.
- Determine whether the rule was active in A or newly enabled.
- Determine whether the new analyzer caught behavior missed by the old version or merely changed mapping.
- Check for false positives using code context and tests where relevant.
- Determine severity and business impact.
- Record owner and remediation guidance.

### Absent Findings

For findings present in A but missing in B:

- Was the rule disabled or did its ID change?
- Was the file excluded or dropped from analysis?
- Did fingerprints change, breaking matching?
- Did the rule fix a false positive?
- Did the parser/semantic engine fail to understand the module?
- Was the finding actually fixed? (In same-commit comparisons, source is unchanged so it cannot be source remediation.)

### Review Sampling

Select samples prioritizing:

- New high-severity rules.
- Critical or high-churn modules.
- Low-confidence findings or unusual locations.
- Unexplained absent findings.
- Rules with large delta counts.
- Findings capable of affecting the Quality Gate.

Record review outcomes: confirmed improvement, expected new detection, false positive, mapping change, regression, unsupported module, or inconclusive.

## 12. Assessing Impact on Quality Gates

An analyzer/profile change can flip many PRs from pass to fail. Simulate the gate across the same commit set before rollout.

Check:

- How many active PRs/branches would fail under the new conditions?
- How many failures come from valuable new findings?
- How many stem from severity mapping or threshold changes?
- How many result from missing reports, import errors, or unanalyzed modules?
- Does the new-code baseline remain intact?
- Do existing exceptions/suppressions remain valid and accurately scoped?
- Does the gate distinguish Failed, Error, and Not evaluated?

### Do Not Automatically Relax Gates to Mask Deltas

If gates fail after an analyzer upgrade, diagnose the root cause first. You can choose a phased rollout, update remediation plans, or adjust the profile with justification. Do not raise thresholds or reset baselines solely to restore green status without recording the decision.

### Shadow Evaluation

Initially, run the new configuration and display results in parallel without using them to block merges/releases. Shadow mode lets teams assess false positives, volume, and performance. Once verified, transition to advisory or enforcement per scope.

## 13. Distinguishing Configuration Errors from Analyzer Regressions

When a module suddenly shows fewer findings or no reports, do not conclude the new analyzer is better. Check:

- Is the module still in project scope?
- Did source roots or exclusions change?
- Did the build produce valid bytecode?
- Is the dependency classpath complete?
- Was the language plugin loaded?
- Are report exporters/importers compatible?
- Did the scanner finish cleanly or time out?
- Is the analyzed file count comparable?

An empty report caused by scanner failure must be flagged Error/Not evaluated. Never treat it as zero findings or a Quality Gate pass.

## 14. Phased Change Rollout

Wide-impact changes should be rolled out gradually.

1. **Lab/PoC:** run on a representative repository or module on the same commit, retaining old/new reports.
2. **Shadow:** run new config in parallel without gate enforcement.
3. **Pilot:** apply to a team/module with an owner and remediation support.
4. **Advisory:** surface findings and gate status without blocking merges for a defined period.
5. **Enforcement:** enable gate within the approved scope.
6. **Observe:** monitor finding deltas, failure rates, false positives, and runtime/feedback.
7. **Expand:** widen rollout once criteria are met.

Not every change needs all phases. A minor false-positive patch may follow a streamlined path; major analyzer upgrades or org-wide profile shifts require broader validation.

## 15. Rollback and Result Recovery

Before deployment, keep ready:

- Old analyzer/plugin version and how to re-pin it.
- Old profile, rule parameters, and exclusions.
- Quality Gate conditions/versions.
- Reports A and B, commit SHA, and run metadata.
- Baseline references and finding mappings.
- Instructions to restore importers or report schemas if needed.

Rollback may be required when an analyzer breaks builds, misreports data, exceeds runtime budgets, or spikes false positives. When rolling back, record scope and timing; do not delete reports from the new config as they serve as investigation evidence.

If finding IDs/fingerprints changed, maintain mappings or aliases so issue history does not break. Do not bulk-close new findings solely because you reverted to an older analyzer.

## 16. Governing Analyzer and Profile Changes

Each change needs an owner and review process proportional to its impact scope.

### Suggested Responsibilities

| Role | Responsibilities |
|---|---|
| Tool/platform owner | Track versions, compatibility, rollout, and rollback |
| Quality profile owner | Review rules, severities, parameters, and exclusions |
| Module/service owner | Assess new findings and codebase impact |
| Security owner | Review security rule changes and high-risk findings |
| CI/CD owner | Verify pipelines, permissions, runtime, and artifact flow |
| Developer/reviewer | Verify sample findings, give feedback, and review remediation guidance |

For organization-wide profile changes, announce new rules, effective dates, affected modules, and how to report false positives in advance. Changes can affect many teams, so never edit configurations without release notes.

### Configuration Version Management

Store profile/gate configs in version control or a system with audit/version history. Record:

- Config version or commit.
- Changer and reviewer.
- Added/removed/updated rules.
- Parameter/severity changes.
- Scope/exclusion changes.
- Effective date and rollout scope.
- Links to impact assessment and approval decision.

If the platform stores profiles outside the repository, retain exports/snapshots to reconstruct past configurations.

## 17. Example Evaluation of an Analyzer Upgrade

Suppose a team upgrades a Java analyzer from version A to B to improve data-flow analysis. The profile stays unchanged and both runs use the same commit.

Hypothetical results:

| Metric | Analyzer A | Analyzer B | Delta |
|---|---:|---:|---:|
| Files analyzed | 1,240 | 1,240 | 0 |
| Raw findings | 320 | 356 | +36 |
| Unique canonical findings | 287 | 309 | +22 |
| New security findings | — | 8 | Needs review |
| Findings absent | — | 14 | Verify rule/mapping |
| Import errors | 0 | 0 | 0 |
| Median runtime | 6m 20s | 7m 05s | +45s |

The team reviews the 8 new security findings:

- 5 findings have new data-flow evidence and are confirmed valuable detections.
- 2 findings are false positives due to an unconfigured framework wrapper.
- 1 finding duplicates an alert from another scanner and is linked to the existing canonical finding.

The team reviews the 14 absent findings:

- 9 findings disappeared because analyzer B fixed a false positive.
- 3 findings had rule IDs replaced and need mapping.
- 2 findings stopped being analyzed due to a module config error; this is a blocker to fix, not resolved.

The conclusion may be that analyzer B improves security detection, but requires framework configuration and rule ID mapping before enforcement. The 45-second runtime increase fits within the pipeline budget. The team can run one more cycle in shadow mode before enabling the pilot.

These figures are purely illustrative, not actual results of any product.

## 18. Impact Assessment Report Template

A report sufficient for reviewers to decide may include:

```text
Change: QCFG-2026-014
Scope: payment-service / Java production sources
Source revision: <commit-sha>

Current configuration:
- Analyzer: <old-version>
- Quality Profile: payments-java-v4
- Quality Gate: payments-gate-v3

Proposed configuration:
- Analyzer: <new-version>
- Quality Profile: payments-java-v4
- Quality Gate: payments-gate-v3

Validation:
- Same commit and build artifacts: PASS
- Import completeness: PASS
- Files analyzed: <old> -> <new>
- Findings: <old> -> <new>
- New/absent/updated findings reviewed: <summary>
- Metric comparability: <pass/limitations>
- Quality Gate simulation: <pass/fail summary>
- Runtime/memory: <old> -> <new>

Decision:
- Accepted benefits: <summary>
- Known limitations: <summary>
- Rollout: <shadow/pilot/advisory/enforcement>
- Owner and review date: <owner/date>
- Rollback reference: <config/version>
```

Placeholders must be replaced with measured results. If a measurement was not performed, state `Not evaluated` and the reason rather than leaving it blank or guessing.

## 19. Common Mistakes

1. **Comparing two different commits:** mixes source impact with analyzer/profile impact.
2. **Comparing only total findings:** ignores rules, severities, identities, and scope.
3. **Treating absent findings as fixed:** rules may be disabled, files excluded, or modules unanalyzed.
4. **Enabling new profiles org-wide immediately:** leaves no time to review false positives or support developers.
5. **Not saving old configuration:** cannot reproduce or roll back.
6. **Changing analyzer, profile, and gate simultaneously:** unable to isolate the cause of deltas.
7. **Not checking report importers:** schema/path mapping shifts drop findings silently.
8. **Comparing metrics with differing definitions:** misinterprets coverage, duplication, complexity, or debt ratio.
9. **Ignoring runtime and resources:** new pipelines breach CI budgets.
10. **Resetting baselines after upgrades:** turns new findings into legacy and hides impact.
11. **Not announcing new rules:** developers are blindsided by sudden PR failures.
12. **No rollback plan:** configuration bugs disrupt the entire pipeline.

## 20. Checklist Before Changing Analyzers or Quality Profiles

### Preparation

- [ ] Goal and change scope clearly documented.
- [ ] Current and proposed analyzer/plugin/profile/gate versions saved.
- [ ] Source revision and comparison baseline pinned.
- [ ] Build, dependencies, exclusions, and source mappings kept stable.
- [ ] Raw reports and old configurations saved for rollback.

### Result Comparison

- [ ] Old and new configurations executed on the exact same commit.
- [ ] Files/modules analyzed and import completeness reconciled.
- [ ] Findings classified into new/unchanged/updated/absent/merged/split.
- [ ] Added/removed rules, severities, and parameters reviewed.
- [ ] Sampled new and absent findings verified.
- [ ] Coverage, duplication, complexity, and debt estimates have equivalent definitions.
- [ ] Runtime, memory, report size, and compatibility measured.

### Gate and Rollout

- [ ] Quality Gate simulated on representative PRs/branches.
- [ ] Failed, Error, and Not evaluated states distinguished.
- [ ] Baselines not reset to mask findings.
- [ ] Shadow/pilot/advisory rollout planned for broad-impact changes.
- [ ] Owners, approvers, announcements, and effective dates defined.
- [ ] Rollback procedure and finding identity mappings ready if needed.

## 21. Practical Principles

- Isolate changes across analyzers, Quality Profiles, exclusions, baselines, and Quality Gates to attribute root causes.
- Compare old and new configurations on the same source revision and equivalent build conditions.
- Retain raw reports, versions, rule metadata, commits, and run IDs for both analyses.
- Classify findings as new, absent, updated, merged, split, and not analyzed; never compare totals alone.
- Review new and absent findings by rule, severity, module, and evidence.
- Verify metrics share definitions, scope, and denominators before comparing.
- Simulate Quality Gates and use shadow rollouts when confidence is not yet high.
- Never treat missing reports or unanalyzed modules as zero findings.
- Version profiles/gates and record change records, owners, approvals, and rollback plans.
- Communicate impact and remediation guidance to developers before enforcement.

Impact assessment lets teams change analyzers or Quality Profiles while understanding why results changed. By pinning source revisions, saving old/new configs, analyzing deltas by rule and identity, verifying metrics, simulating Quality Gates, and rolling out carefully, teams gain new detection capabilities without breaking history or causing unexpected disruptions in the development workflow.
