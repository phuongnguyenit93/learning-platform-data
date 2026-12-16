# Assessing Current Quality and Evidence-Generation Capability

When introducing continuous quality inspection to a long-lived codebase, a team needs to understand the current state before selecting rules, setting a quality gate, or requiring higher coverage. Legacy code often has a long history of changes, multiple modules with varying levels of criticality, uneven tests, and build processes that depend on specific environments. Starting with a repository-wide quality threshold without understanding the input data can generate floods of hard-to-address warnings or lead to decisions based on unreliable reports.

Assessing the current state aims to answer two questions: **what is the system's current quality level according to existing evidence, and how reliably can the team generate new evidence?** The first question examines source code, tests, findings, coverage, duplication, complexity, dependencies, and operational risk. The second question examines the ability to rebuild, run tests, collect reports, analyze the right commit, and trace results in CI.

The output of the assessment is a baseline with clear scope, data sources, and limitations. The baseline helps the team prioritize improvements on legacy code, track trends, and apply the principle of not degrading quality further when changing code.

## 1. Assessment Objectives and Scope

The assessment is not meant to prove the entire system is bug-free. It creates a verifiable picture of what is known, what is unknown, and what needs further measurement.

Primary objectives:

- Identify the repositories, modules, services, and business flows in scope.
- Identify which code is actively used, which rarely changes, and which carries high risk.
- Evaluate the ability to build and run tests repeatably.
- Collect coverage, static analysis, duplication, and complexity reports if supported by the tools.
- Inventory existing findings, distinguishing legacy issues, new issues, and unverified alerts.
- Evaluate the quality of evidence: source, timestamp, commit, configuration, and reproducibility.
- Identify gaps in tooling, tests, data, and CI workflows.
- Create a baseline for planning gradual adoption on legacy code.

Scope must be clearly documented before collecting data. An assessment may cover an entire repository, a service, a group of modules, or a business flow. Do not extrapolate results from an inspected module to modules that have not been built or scanned.

### Unit of Assessment

Depending on the system, the unit of assessment may be a repository/project, a module or package, an independently deployed service, a shared component, or a critical business flow such as payments, authorization, and data processing.

Choose a unit small enough to identify owners and improvement actions, yet large enough to see dependencies and cross-module impact. For a monorepo, a single aggregate report can hide weak modules; a breakdown by component is necessary.

## 2. Mapping the Codebase Before Measuring

Before running an analyzer, understand the repository structure and how the code is built. Identify languages, build tools, runtimes, modules, entry points, generated code, internal libraries, and key dependencies.

An initial inventory may include:

| Item | Information to Record | Why It Is Needed |
|---|---|---|
| Repository | Internal URL, default branch, owner | Identify source and accountable owner |
| Module/service | Name, path, deployment boundary | Partition report scope |
| Language/runtime | Language, JDK/runtime version | Choose analyzer and build environment |
| Build system | Gradle, Maven, npm, Make, or other tools | Determine how to reproduce the build |
| Entry point | Application, job, function, or library | Understand executed code |
| Dependency | Key internal and external libraries | Identify risk and change impact |
| Test | Unit, integration, contract, end-to-end | Understand existing behavioral evidence |
| Generated code | Directory and generation mechanism | Avoid miscalculating metrics or editing wrong files |
| CI workflow | Jobs, triggers, runners, and artifacts | Evaluate automation capability |
| Owner | Responsible team or individual | Link findings to action |

### Identifying Code Within Analysis Scope

Not every file in a repository is production code. There may be generated code, vendor code, fixtures, examples, migrations, build scripts, and tests. Clearly define include/exclude paths and their rationale.

Overly broad exclusions can hide code that needs inspection; including all generated files in metrics can cause coverage or duplication not to reflect the quality of team-maintained code. Every exclusion rule needs an owner, rationale, and scope.

| File Group | Expected Handling | What to Verify |
|---|---|---|
| Production source code | Analyze and track | Whether it is included in the actual build |
| Test code | Run tests, possibly apply separate rules | Whether it is properly recognized as tests |
| Generated source | Decide whether to scan or exclude from metrics | Whether it can be regenerated from schema |
| Vendor/third-party code | Usually separated from team-owned code | Whether it is vendored or modified internally |
| Migration/configuration | Evaluate under separate risk criteria | Whether it affects data and environment |
| Build scripts | Inspect because they affect the pipeline | Whether they can run from a clean checkout |

## 3. Assessing Rebuild Capability

Analysis evidence is only trustworthy if the team knows exactly which source and environment were built. In a legacy codebase, the build may depend on an old JDK, an internal package registry, environment variables, configuration files outside the repository, or services that are no longer active.

Try building from a clean checkout in an environment close to the intended CI. Record:

- Commit SHA and branch built.
- Operating system, architecture, and runtime version.
- Build tool and plugin versions.
- Resolved dependencies and repository sources.
- Non-sensitive environment variables affecting the build.
- Which steps require secrets or special access permissions.
- Which steps depend on external services.
- Build duration and reproducible errors.

### A Successful Build Does Not Guarantee Quality Evidence Generation

A build command may only compile without running tests, generating coverage, or executing an analyzer. Explicitly list the actual tasks/goals executed and artifacts produced.

For Java projects, example commands that may be used for assessment:

~~~bash
./gradlew clean build
./gradlew tasks
./gradlew test
~~~

Or Maven:

~~~bash
mvn --batch-mode clean verify
mvn help:effective-pom
~~~

These are reference commands; actual tasks and plugins depend on project configuration. Do not assume `build` or `verify` already includes all quality checks. Inspect the task graph, Maven lifecycle, and job logs to see what is actually executed.

### Classifying Build Outcomes

| Status | Meaning | How to Record |
|---|---|---|
| Clean checkout build succeeded | Build is reproducible in the tested environment | Record commit, environment, and command |
| Build failed due to code | Compilation or source-related configuration errors exist | Record errors and affected modules |
| Build failed due to environment | Missing toolchain, registry, secret, or service | Note clearly that this is not yet evidence of source quality |
| Partial build only | Some modules/tasks were not executed | Mark unverified scope |
| Non-reproducible build | Results depend on uncontrolled conditions | Investigate dependencies, generated code, and environment |

Do not lump infrastructure failures together with source code errors. Conversely, do not mark a build as passing if some modules were skipped without documenting it.

## 4. Inventorying Tests and Behavioral Evidence Capability

Tests tell the team which system behaviors can be verified. When assessing legacy code, understand both test quantity and their quality and reliability.

Test classification:

- **Unit test:** verifies a function, class, or small component in relative isolation.
- **Integration test:** verifies interactions among modules, databases, message brokers, or services.
- **Contract test:** verifies the contract between producer and consumer.
- **End-to-end test:** verifies user or business flows across the system.
- **Regression test:** reproduces a past bug to ensure it does not recur.
- **Characterization test:** records current behavior of legacy code when specifications are incomplete.

For legacy code, characterization tests are useful when the team cannot immediately determine the intended behavior yet needs to refactor safely. A test recording current behavior does not by itself prove that behavior is business-correct; mark assumptions and confirm with the owner.

### Checking Test Quality

Do not just count test cases. Examine:

- Do tests have assertions checking important outcomes?
- Do tests run reliably across multiple runs?
- Do tests depend on order, timing, or shared data?
- Can tests run from a clean checkout?
- Do tests cover important error branches and boundary conditions?
- Do test failures point clearly to the cause?
- Are there tests disabled, ignored, or quarantined for too long?
- Do tests verify behavior or only verify that a method was called?

A test suite with many tests but weak assertions can create a false sense of security. Record these limitations alongside coverage figures.

### Flaky and Skipped Tests

If tests are unstable, a passing result from a single run is insufficient to draw conclusions. Record repeated failure rates, environment, timing, and external dependencies. Skipped tests must have a reason, owner, and remediation plan; do not count them as evidence of executed tests.

## 5. Evaluating Existing Coverage

Coverage indicates which parts of the code were executed during a test run as defined by the tool. Common types include line coverage, statement coverage, branch coverage, and function/method coverage.

Different tools may define metrics and denominators differently. When comparing, use the same coverage type, file scope, and exclusion rules.

### What to Check in the Report

- Which test run generated the report?
- Which commit SHA does the report belong to?
- Are the right modules and source sets included?
- Are generated code and test code mistakenly counted?
- Are there source files that are unmapped or uninstrumented?
- Is branch coverage enabled and supported?
- Do skipped or failing tests affect how the report is generated?
- Was the report imported by the scanner in the right format and at the right time?

Overall coverage can hide critical modules with low coverage. Review overall coverage, per-module coverage, and high-risk code areas.

### Coverage Does Not Prove Test Quality

A line of code can execute without an assertion checking the outcome. A test can traverse a branch without verifying side effects or final state. Therefore, coverage must be read together with test cases, assertions, and business risk.

For example, a fee-calculation method may achieve high line coverage while missing tests at the fee-waiver threshold, refund cases, or invalid inputs. A coverage report is a signal to find gaps, not sole proof of correctness.

## 6. Surveying Static Analysis Findings

Static analysis can detect potential bugs, security issues, convention violations, and maintainability problems without running the full application. On a legacy codebase, the first scan typically surfaces many pre-existing findings.

During the survey, record:

- Tool name, version, and engine.
- Rule set or quality profile revision.
- Analyzed project/module and commit.
- Include/exclude paths.
- Findings by rule, type, and severity.
- New findings relative to baseline if supported by the tool.
- False positives or unverified findings.
- Suppressions and reasons.
- Whether analysis completed.

### Classifying Findings

| Group | Verification Question |
|---|---|
| Bug/error | Is there an execution path that causes incorrect behavior or a crash? |
| Security | Is it exploitable in the application context and actual permissions? |
| Reliability | Can it cause operational failures, data loss, or service degradation? |
| Maintainability | Does it make changes hard to understand, test, or modify? |
| Style/convention | Does it affect readability or team standards? |
| False positive | Was the rule applied to the wrong context or missing information? |
| Needs review | Not enough evidence yet to determine impact |

Do not equate a tool's severity level with business risk. Critical findings need verification along data paths, exploitability, exposure, and actual impact. Style findings may carry lower risk yet remain useful for standardizing new code.

### Distinguishing Old and New Findings

If the scanner supports a new code definition or baseline, explicitly record the reference point used. You cannot call a finding old merely because it sits in an old file; it may have just been triggered by a recent change. Inspect timestamp, diff scope, baseline, and how the tool matches findings.

If no reliable analysis history exists yet, the first scan should be recorded as a baseline scan. Do not declare all findings confirmed legacy debt without historical data.

## 7. Surveying Duplication and Complexity

Duplication and complexity provide visibility into maintainability. They are useful for spotting repeated code or hard-to-follow control structures, though you must understand the tool's definitions.

### Duplication

Check:

- Whether the tool detects duplication by tokens, lines, or structure.
- Minimum code block threshold.
- Whether variable names, whitespace, or literals are normalized.
- Whether generated, test, migration, or vendor files are excluded.
- Whether the metric counts blocks, duplicated lines, or percentage over which scope.
- Whether duplicated blocks share business meaning or are merely syntactically similar.

Duplication does not always need to be eliminated. Some similar blocks may represent different business rules or need separation to avoid coupling. Prioritize duplication that shares meaning and typically changes together.

### Complexity

There are several different metrics:

- Cyclomatic complexity estimates the number of independent paths through control structures.
- Cognitive complexity estimates how hard it is to understand nested logic and control flow.
- Some tools compute complexity at the method, file, or module level.

Do not directly compare complexity numbers from two tools if definitions and scopes differ. Look at methods exceeding thresholds, conditional branches, nesting depth, and testability. High complexity is a signal to review, not automatic proof of a bug.

### Using Metrics to Find Priority Areas

Combine duplication and complexity with change frequency and business criticality. A high-complexity module that rarely changes and has little impact may be a lower priority than a moderate-complexity module that repeatedly causes incidents.

## 8. Combining Change History and Operational Data

Static metrics only reveal part of the risk. Change history and operational evidence help reveal which areas frequently cause problems.

You can collect:

- Commit frequency and number of contributors routinely editing a module.
- Files or modules with frequent hotfixes.
- Reported bugs and regressions.
- Related incidents, rollbacks, or hotfixes.
- Recovery time and service impact level.
- Dependencies with difficult upgrade histories or security risks.
- Modules with few owners or knowledge concentrated in one person.

Git history can help identify frequently changed areas:

~~~bash
git log --oneline --decorate -n 30
git log --format='%H %ad %s' --date=short -- path/to/module
git shortlog -sne
~~~

These commands only provide commit and author traces according to Git data. They do not prove quality or individual accountability. Use history to find areas needing support, understand dependencies, and allocate reviews; do not use commit counts to rank developers.

### Hotspot: Combining Complexity and Change Frequency

A hotspot can be identified by combining complexity level or notable finding counts, file/module change frequency, business impact, bug or incident history, testability, and clarity of ownership.

This is a relative prioritization approach. Do not assign an exact risk score without a sound model and sufficient data. You can classify High/Medium/Low with rationale and an owner confirming it.

## 9. Evaluating Evidence-Generation Capability in CI

After understanding the codebase, verify that the pipeline can produce consistent reports for each commit or PR.

A typical evidence flow includes:

1. Check out the exact source commit and fetch required Git history.
2. Prepare runtime, build tool, dependencies, and configuration.
3. Build the modules in scope.
4. Run tests by group and generate test reports.
5. Generate coverage reports from that exact test run.
6. Run the analyzer with the defined rules/profile.
7. Send reports to the analysis platform or store artifacts.
8. Evaluate the quality gate and publish CI/PR status.
9. Store metadata for traceability and reproducibility.

Not every job must run all steps. However, if a report is used as a merge condition, verify that it was generated, uploaded, and evaluated successfully on the exact commit.

### Checking Minimum Metadata

| Metadata | Role |
|---|---|
| Repository/project | Identifies the codebase |
| Commit SHA | Pinpoints the exact source |
| Branch/PR key | Identifies the evaluated target |
| Base SHA/baseline | Defines new code scope |
| Build tool and runtime version | Reproduces the environment |
| Analyzer/scanner version | Reproduces the analysis method |
| Rule/profile revision | Reproduces the criteria |
| Test selection and test status | Shows which tests ran |
| Report path/format | Accesses raw data |
| CI run ID and timestamp | Traces the execution |
| Analysis status | Distinguishes complete, failed, or incomplete |

If the scanner runs on a different commit than the one that generated the coverage report, do not combine the two datasets as though they describe the same version.

## 10. Evaluating Evidence Reliability

A report full of numbers is not necessarily good evidence. Evidence needs sufficient provenance, scope, and reproducibility for others to verify.

It can be evaluated across six criteria:

1. **Provenance:** knowing the tool, version, pipeline, and commit that produced the data.
2. **Scope:** knowing which modules, files, code types, and exclusions apply.
3. **Freshness:** knowing when it was generated and whether the data still matches current source.
4. **Reproducibility:** whether it can be re-run with the same inputs and differences explained.
5. **Integrity:** artifacts have not been replaced, mixed from another run, or altered after creation.
6. **Relevance:** whether metrics and findings answer the quality question being evaluated.

For example, a coverage report lacking a commit SHA and clear test run is weak evidence. A static analysis report with scanner version, profile revision, source SHA, project scope, and completion status is much more traceable evidence.

### Reliability Tiers

| Tier | Characteristics | How to Use |
|---|---|---|
| Verified | Complete provenance, commit, config, scope, and status; reproducible | Can be used as a baseline or appropriate gate condition |
| Conditional | Report exists but lacks some metadata or has incomplete scope | Use to guide investigation; verify before blocking merges |
| Informational | Manual, stale, or unclear-origin data | Use only to form hypotheses and plan recollection |
| Invalid | Wrong commit, wrong project, corrupted report, or mixed sources | Do not use to draw quality conclusions |

Do not turn these tiers into a pseudo-precise numerical score. Explicitly state the reason for assigning a tier and what evidence is missing.

## 11. Creating a Current-State Baseline

A baseline is a controlled snapshot of quality status at a specific milestone. It helps distinguish pre-existing issues from new changes and track improvement over time.

A baseline should record:

- Commit SHA and creation date.
- Repository, project, and modules in scope.
- Build/test status.
- Coverage by metric type and scope.
- Findings by type, severity, and rule.
- Duplication and complexity per tool definition.
- Rule/profile revision.
- Scanner/analyzer version.
- Excluded files/paths.
- Errors or limitations causing incomplete data.
- Confirming owner and location of original reports.

### Do Not Treat the First Scan as Absolute Truth

The first analysis may be affected by missing Git history, an uncalibrated profile, incorrect file mapping, or unimported coverage reports. Before locking the baseline, check logs and sample findings to confirm the results are meaningful.

If data is incomplete, you can create a provisional baseline with explicit status and limitations. Do not use a provisional baseline to claim every module has been inspected.

### Example Baseline Table

| Module | Build | Test | Coverage | Critical Findings | Duplication | Complexity | Reliability |
|---|---|---|---|---|---|---|---|
| order-service | Verified | Unit tests pass | Report available | Needs triage | Report available | Report available | Verified |
| payment-adapter | Partial build | Integration tests not run | Not available | Insufficient data | Report available | Report available | Conditional |
| legacy-import | Build failed due to environment | Not run | Not available | Not scanned | Not available | Not available | Insufficient evidence |

Statuses in the table are illustrative examples, not metrics from an actual project. When conducting a real survey, fill in measured data and keep unknown statuses as unknown rather than estimating.

## 12. Identifying Evidence Gaps

A useful assessment output must point out what data is missing and how to generate it.

| Gap | Consequence | Evidence-Collection Action |
|---|---|---|
| Cannot build from clean checkout | Unknown whether current source is reproducible | Restore toolchain, dependencies, and environment config |
| No tests for critical module | Hard to verify behavior when modifying | Write characterization tests or risk-based tests |
| Coverage report not generated | Unknown which code tests execute | Configure coverage tool and verify mapping |
| Scanner does not recognize PRs | Cannot identify new findings | Fix Git metadata, merge base, and PR integration |
| Rules/profile not versioned | Hard to compare results across runs | Store profile revision and config alongside reports |
| Findings have no owner | Nobody verifies or addresses them | Assign ownership by module or domain |
| Report not tied to commit | Cannot trace analyzed source | Save SHA and CI run metadata |
| Flaky or skipped tests | Pass/fail is unstable | Classify, time-boxed quarantine, and fix |
| Generated code miscounted | Metrics do not reflect team-maintained code | Define include/exclude and verify samples |

Gaps are not always failures. A project may not yet need a specific metric, or a tool may not support that code type. What matters is stating clearly whether something is unmeasured, unsupported, or measured as zero.

## 13. Prioritizing Modules for Improvement

Do not prioritize solely on finding counts or coverage percentages. A module with many warnings but low impact may be less risky than a small module processing sensitive data.

Each module can be evaluated across these dimensions:

- **Business impact:** how severely do bugs affect users, money, data, or critical workflows?
- **Exposure:** is the module called externally or handling untrusted data?
- **Change frequency:** is the module frequently edited?
- **Defect history:** are there recurring bugs, incidents, or rollbacks?
- **Testability:** does the team have reliable enough tests to make safe edits?
- **Complexity and findings:** are there hard-to-understand, duplicated areas, or serious alerts?
- **Ownership:** are there people who understand the system and take responsibility?

### Qualitative Priority Matrix

| Priority | Signals | Direction of Action |
|---|---|---|
| High | Large impact, high exposure, critical bugs, or frequent changes | Add critical tests, triage findings, and protect new changes first |
| Medium | Significant technical debt but lower impact or frequency | Plan module-by-module improvements and track trends |
| Low | Few changes, limited impact, and no evidence of significant defects | Keep baseline, address when changes or suitable needs arise |
| Undetermined | Missing owner, build, or basic evidence | Prioritize observability and verification capability first |

This matrix supports discussion, not a standardized risk calculation. Each decision should record its rationale and accountable owner.

## 14. Example Assessment of a Legacy Module

Suppose a team needs to modify the `legacy-import` module, which reads partner files, normalizes data, and writes to the main system. Business documentation is incomplete, tests cover only a few valid cases, and few people understand the module.

An assessment can proceed as follows:

1. Identify owner, input files, outputs, dependencies, and call sites.
2. Build the module from a clean checkout and record JDK, dependencies, and manual steps.
3. Inventory unit/integration tests, skipped tests, and fixture data.
4. Run existing tests multiple times to check stability.
5. Generate a coverage report and confirm the report maps accurately to source.
6. Run static analysis with a versioned profile; triage findings related to parsing, exception handling, and invalid data.
7. Check duplication/complexity in parsing, mapping, and validation steps.
8. Cross-reference defect history, hotfixes, and recent changes.
9. Identify edge cases needing characterization tests: empty files, missing columns, differing encodings, duplicate data, and invalid records.
10. Record baseline, limitations, and priority actions.

Example qualitative assessment result:

| Observation | Evidence | Limitation | Next Action |
|---|---|---|---|
| Build only runs with an old JDK | Build logs and runtime version | Not yet tested on newer runtime | Record current toolchain, schedule separate upgrade spike |
| Tests only cover happy paths | Test list and coverage report | Coverage does not confirm strong assertions | Add characterization tests for boundary inputs |
| Mapping function has high complexity | Analyzer report and code review | Metric does not prove a bug | Split logic after protective tests are in place |
| Findings exist on input handling | Rule ID, location, and sample data | Exploitability not yet verified | Review data paths and exposure level |
| Module lacks clear ownership | Ownership map and review history | Git author does not fully reflect knowledge | Assign owner and document knowledge |

The table does not assign fabricated percentages or finding counts. When executing a real assessment, fill in only measured values and link to original reports or logs.

## 15. Turning the Baseline into a Phased Adoption Plan

After the assessment, avoid creating a large, unordered refactoring list. Turn findings into verifiable steps.

### Phase 1: Restore Reproducibility

- Standardize toolchain and build commands.
- Document dependencies and package sources.
- Separate environment failures from code errors.
- Enable CI to build the exact module scope.

### Phase 2: Build Behavioral Evidence

- Select critical tests based on risk.
- Add characterization tests where specs are incomplete.
- Fix flaky or skipped tests.
- Generate coverage reports tied to commits.

### Phase 3: Establish Analysis Baseline

- Select appropriate scanner and rules/profile.
- Verify source scope and generated code.
- Triage critical findings and false positives.
- Record duplication, complexity, and related metrics.
- Store metadata, original reports, and limitations.

### Phase 4: Protect New Code

- Run quick checks and CI on new changes.
- Apply a quality gate first to new code once data is trustworthy.
- Require new critical findings to be fixed or have approved exceptions.
- Track coverage and metrics on modified code.

### Phase 5: Reduce Legacy Technical Debt by Priority

- Pick hotspots with high risk and high change frequency.
- Add tests before refactoring.
- Address findings with real impact.
- Track trends rather than comparing a single scan.
- Update the baseline under control when scope or tooling changes.

Do not enforce a single coverage or complexity threshold across every module. Goals and gate conditions should reflect system type, risk, and evidence reliability.

## 16. Common Pitfalls When Surveying Legacy Code

| Mistake | Why It Misleads | How to Avoid |
|---|---|---|
| Using one scan as absolute truth | May miss Git history, reports, or config | Check completion status and metadata |
| Comparing coverage across tools/scopes | Denominators and definitions differ | Standardize metric type and include/exclude |
| Treating every finding as a bug | Rules may flag style or false positives | Triage by context and impact |
| Treating findings in old files as old debt | A finding may be newly triggered by a change | Use proper baseline and diff |
| Enabling a repo-wide gate immediately | Legacy debt may block all PRs | Gate new code first |
| Excluding too many files | Improves metrics artificially while hiding risky code | Document rationale and review exclusions |
| Counting test cases only | Does not reveal assertions or stability | Review test quality and test reports |
| Using Git author to evaluate individuals | Commits do not reflect full contribution or ownership | Use history to find modules and support knowledge sharing |
| Mixing reports from different commits | Results cannot be traced | Attach every report to SHA and CI run |
| Treating CI failure as source error | May be caused by runner, proxy, registry, or credentials | Classify failures by layer |

## 17. Evidence Register Template

An evidence register helps the team know which source backs each conclusion and what is still missing. It can be managed in a table or an internal tracking system.

| ID | Component | Question | Evidence Source | Commit/Run | Status | Owner | Next Action |
|---|---|---|---|---|---|---|---|
| EV-001 | Build | Is a clean build reproducible? | CI log | SHA/run ID | Verified / Conditional / Missing | Team | Fix or confirm |
| EV-002 | Test | Do critical tests run reliably? | Test report | SHA/run ID | ... | ... | ... |
| EV-003 | Coverage | Does the report match source and test run? | Coverage XML/HTML | SHA/run ID | ... | ... | ... |
| EV-004 | Static analysis | Are findings traceable? | Scanner report | SHA/run ID | ... | ... | ... |
| EV-005 | Duplication | Does the metric use consistent scope across runs? | Analyzer report | SHA/run ID | ... | ... | ... |
| EV-006 | Complexity | Do hotspots need review? | Analyzer report and review | SHA/run ID | ... | ... | ... |
| EV-007 | Operations | Does the module have recurring bugs/incidents? | Incident and issue tracker | ID/timestamp | ... | ... | ... |

Do not store tokens, customer data, or sensitive content in the evidence register. Store only paths, identifiers, and necessary metadata; control access to original reports according to organizational policy.

## 18. Checklist for Assessing Current Quality and Evidence-Generation Capability

- [ ] Repository, module, and service scope is defined.
- [ ] Owners and component boundaries are documented.
- [ ] Languages, runtimes, build tools, and dependencies are inventoried.
- [ ] Generated code, vendor code, test code, and config files are classified.
- [ ] Build was tested from a clean checkout with environment recorded.
- [ ] Source errors are distinguished from runner or dependency failures.
- [ ] Tests are classified into unit, integration, contract, end-to-end, and regression.
- [ ] Flaky, ignored, and assertion-less tests are documented.
- [ ] Coverage reports are tied to the exact commit and test run.
- [ ] Static analysis records scanner version, profile, and completion status.
- [ ] Findings are classified and have verification status.
- [ ] Duplication and complexity are interpreted per tool definitions.
- [ ] Change history and operational evidence are reviewed per module.
- [ ] Each report carries its source SHA, CI run, and configuration.
- [ ] Evidence gaps are recorded separately from confirmed quality defects.
- [ ] Baseline records scope, timestamp, limitations, and confirming owner.
- [ ] Priority modules are selected by impact, exposure, churn, and testability.
- [ ] A plan exists to protect new code before tackling all legacy debt.
- [ ] Evidence register lists source, owner, and next actions.

Assessing current quality and evidence-generation capability is the starting step for adopting continuous inspection on a legacy codebase. When the team understands code scope, build/test capability, metrics, findings, and the reliability of each report, the baseline reflects verified facts rather than disconnected numbers. From that baseline, the team can protect new changes first, add evidence in high-risk areas, and remediate legacy technical debt in an explainable, measurable order.
