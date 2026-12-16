# Distinguishing Code Quality from Inspection-System Health

A continuous inspection report typically displays findings, coverage, duplication, complexity, quality gates, and trends over time. These results describe the quality of source code within the analyzed scope. However, to trust the report, a team must also know whether the system producing the report is working properly: did the scanner run completely, were rules enabled, is the data fresh, does the report match the right commit, and did the pipeline finish?

These are two distinct subjects of evaluation:

- **Code quality:** the degree to which source code meets requirements for correctness, security, maintainability, testability, and related technical attributes.
- **Inspection-system health:** the capability of analyzers, build pipelines, configurations, data, and integration workflows to produce complete, accurate, timely, and traceable results.

A codebase may have high quality while the inspection system is broken or missing large scopes. Conversely, the inspection system may run reliably, completely, and quickly while the source code still contains many bugs. Thus, a dashboard showing few findings or a green quality gate is not enough to conclude software is good without confirming the inspection system is healthy.

This lesson explains how to distinguish the two concepts, choose metrics for each group, read two-dimensional reports, and handle situations that commonly lead to false conclusions across commits, pull requests (PRs), and CI.

## 1. Two Subjects of Measurement

Continuous inspection produces data about source code by running checks against a specific revision. To interpret results properly, first know whether each metric describes the product or the measurement process.

### 1.1. Code Quality

Code quality is the set of attributes belonging to software and source code. Commonly tracked dimensions include:

- **Correctness:** does behavior satisfy requirements and contracts?
- **Reliability:** does code handle errors, states, and resources properly?
- **Security:** are there exploitable weaknesses?
- **Maintainability:** is code easy to read, understand, modify, and extend?
- **Testability:** can behavior be reliably tested?
- **Performance:** does code meet performance requirements in its usage context?
- **Compatibility:** do changes preserve compatibility with consumers, runtimes, and data?

Findings and metrics such as bugs, vulnerabilities, code smells, coverage, duplication, and complexity provide evidence for several of these dimensions. They do not represent all of product quality.

### 1.2. Inspection-System Health

Inspection-system health describes the ability to produce trustworthy quality evidence. Relevant components include:

- Build tools and test runners.
- Static analyzers, SAST, SCA, and coverage tools.
- Rule sets, quality profiles, and gate thresholds.
- Scope, exclusion, and source-set configurations.
- CI runners, dependency repositories, and test environments.
- Mechanisms for collecting, storing, and displaying reports.
- Linking reports to repository, branch, and commit SHA.
- Error handling, retries, suppressions, and exception workflows.

A healthy inspection system must run reliably, check the right scope, use known configurations, produce fresh reports, detect relevant issues, and clearly signal when it cannot reach a conclusion.

### 1.3. Comparing the Two Groups

| Question | Code Quality | Inspection-System Health |
|---|---|---|
| Subject | Source code and software behavior | Analyzers, pipelines, configurations, and data |
| Example metrics | Bugs, vulnerabilities, coverage, duplication, complexity | Scan success, scope coverage, report freshness, duration, error rate |
| When poor | Code has defects or is hard to maintain | Inspection results are incomplete or untrustworthy |
| Evidence | Findings, tests, metrics, incidents, reviews | Logs, analysis metadata, reports, task graphs, tool versions |
| Owner | Developers and product-owning teams | Platform/DevEx, quality owners, and repository maintainers |
| Action | Fix code, add tests, refactor, reduce risk | Fix pipelines, configs, analyzers, data, or integrations |

The two groups are related yet do not substitute for one another. A pipeline error does not prove the code has bugs; a report with zero findings does not prove code is good if the scanner never ran.

## 2. Two-Axis Matrix: Code Quality and Measurement Trustworthiness

Two axes can be used to read a repository's condition:

1. Level of code quality per available evidence.
2. Trustworthiness of the inspection system producing that evidence.

| Code Quality | Weak Inspection Health | Healthy Inspection Health |
|---|---|---|
| High | Code looks good, yet lacks trustworthy evidence | Good quality and trustworthy measurement |
| Low | Code has risks and inspection results cannot yet be trusted | Trustworthy measurement detected many code issues |

### 2.1. Good Code, Healthy Inspection System

This is the desired state. Mandatory checks succeed, scope is clear, reports are fresh and traceable. Findings are resolved or within policy-accepted risk levels.

Teams still need to watch trends to catch regressions. One green run does not guarantee future quality stays high.

### 2.2. Code Looks Good, Weak Inspection System

A dashboard may report zero findings, yet:
- The scanner did not run.
- A module was excluded from scope.
- Coverage reports were not generated.
- The analyzer used an empty profile or lacked rules.
- CI attached an old report to a new commit.
- Integration tests were skipped.
- A job failed yet the pipeline still rolled up as green.

This is a dangerous state because the team gets a false sense of security. Restore measurement capability before concluding code quality is good.

### 2.3. Healthy Inspection System, Code Still Has Many Issues

Scanners run thoroughly and generate trustworthy findings, while the codebase carries many bugs, vulnerabilities, test gaps, or high complexity. This is not a failure of the inspection system; it is evidence that the system successfully exposed problems clearly.

The primary action is prioritizing remediation by impact while keeping pipeline reliability intact.

### 2.4. Code Has Issues and the Inspection System Is Also Weak

This case requires two-pronged action. The team needs to fix known risks while restoring analyzers, tests, reports, and quality gates so issues stop slipping past.

Do not wait to perfect the entire pipeline before fixing a confirmed severe vulnerability.

## 3. Do Not Equate a Green Quality Gate with Good Code Quality

A quality gate is a decision based on a set of conditions and data at analysis time. A green gate only means configured conditions evaluated as passing across the inspected scope.

A green gate does not prove:
- All source code was analyzed.
- All necessary rules were enabled.
- Tests cover every critical behavior.
- Analyzers have no false negatives.
- Runtime is bug-free.
- The report reflects the latest commit.
- Excluded areas carry no risk.
- Architecture and operational quality are good.

To interpret a gate, check both the outcome and the completeness of measurement.

### 3.1. Gate Passes with Missing Evidence

Suppose a PR shows Quality Gate Passed while no coverage report exists. The gate might check only static analyzer findings and have no coverage condition. In that case, passing status does not mean coverage met expectations; it means coverage was not evaluated by that gate.

If coverage is a required check, missing reports must surface as incomplete or error per policy—never defaulting to 100% or 0% and yielding wrong conclusions.

### 3.2. Gate Fails Due to the Inspection System

An analyzer may time out, lose repository connectivity, or fail to load a rule set. This is a tool/infrastructure failure. It does not prove code violates rules, nor does it provide evidence that code passes.

CI should distinguish:
- Passed: check completed and conditions were met.
- Failed: check completed and found unmet conditions.
- Error: tool or environment could not complete.
- Incomplete: part of required data is missing.
- Stale: results belong to an older revision.
- Skipped: step was skipped by configuration or condition.

Merge policies must specify how to handle Error, Incomplete, and Skipped. Never convert these states into Passed.

## 4. Code Quality Metrics

Code quality metrics describe defects or characteristics of source code. Each metric must be understood by its definition, scope, and limitations.

### 4.1. Correctness and Bug Findings

Can track:
- Bug findings by severity.
- New findings on changed code.
- Confirmed, unresolved findings.
- Findings reappearing after closure.
- Production bugs linked to modules.
- Post-remediation regression rate.

Static analysis catches many bug patterns yet cannot prove zero defects remain. Tests and runtime data add behavioral evidence.

### 4.2. Security

Can track:
- Confirmed vulnerabilities by severity.
- Unreviewed security hotspots.
- Dependency vulnerabilities and patch age.
- Secret exposures.
- New findings on PRs.
- Time from detection to remediation.
- Accepted risks and review dates.

Do not combine vulnerabilities, hotspots, and dependency advisories into a single total because they have different statuses and required actions.

### 4.3. Coverage

Coverage indicates how much code executed during tests as measured by the tool. Can track line coverage, branch coverage, or condition coverage.

Read alongside:
- Included source scope.
- Which test tasks ran.
- Whether the report is fresh.
- Whether generated code or test fixtures were mistakenly included.
- Whether assertions verify behavior or merely execute lines.
- Whether critical modules have tests for error paths and boundaries.

Coverage is evidence of execution, not sufficient proof of test quality.

### 4.4. Duplication

Duplication reflects repeated code blocks per the analyzer's algorithm. Distinguish:
- Clones sharing the same business meaning.
- Similar structures representing different policies.
- Auto-generated code.
- Necessary boilerplate patterns.
- Duplication addressable via an appropriate abstraction.

Do not set a goal to eliminate every clone. A shared abstraction across wrong boundaries can increase coupling and make code harder to change.

### 4.5. Complexity and Maintainability

Can track:
- Cyclomatic complexity.
- Cognitive complexity.
- Method/class/module metrics.
- LOC and component sizes.
- Coupling and dependency cycles.
- Complexity trends on new code.

Metrics must align with their measurement level. A method's complexity does not directly represent module architecture. High values are signals to review, not automatic proof of bad code.

### 4.6. Technical Debt

Can track:
- Open debt items by team and priority.
- Estimated principal and observed interest.
- Debt age and review dates.
- Findings linked to debt items.
- Rate of new debt vs. resolved debt.
- Recurring debt items.

Do not rely on total estimated effort as a single metric. Prioritize debt by impact, change frequency, risk, and cost of continued delay.

## 5. Inspection-System Health Metrics

Inspection-system health needs its own metric suite. These metrics tell whether code quality results are trustworthy and sufficiently fresh.

### 5.1. Scan Completion Rate

Ratio of required analyses that completed successfully to total requested runs.

\[
CompletionRate = \frac{CompletedAnalyses}{RequestedAnalyses} \times 100\%
\]

Clearly define the denominator:
- Are user-canceled runs counted?
- Are retries counted as separate analysis runs?
- Are analyzer errors distinguished from infrastructure errors?
- Are pipelines skipped by configuration counted?

Counting only successful runs can make the rate look artificially healthy because runs that failed to execute drop out of the denominator.

### 5.2. Scope Coverage

Scope coverage indicates whether the expected scope was actually inspected. For instance, if a repository has 20 modules yet the analyzer picks up only 17, the report must call out the three missing modules.

Can track:
- Expected vs. actually analyzed module counts.
- Eligible vs. scanned source file counts.
- Percentage of excluded files.
- Percentage of test source sets executed.
- Unsupported languages or directories.
- New modules not yet added to project config.

Do not measure scope coverage solely by file counts if module sizes vary widely. Report scope by module alongside exclusion reasons.

### 5.3. Report Freshness

Freshness measures how recent a report is relative to the target revision.

A report may succeed yet belong to an older commit. Once a developer pushes another commit, the older result is no longer evidence for the current head.

Can track:
- Report commit SHA.
- PR head SHA at result time.
- Target SHA if analyzing merge results.
- Completion timestamp.
- Report age when used for decisions.
- Percentage of PRs with stale reports.

Reports must tie to the exact commit and analysis ID. A recent timestamp alone does not prove freshness if the SHA mismatches.

### 5.4. Analysis Duration and Feedback Latency

Distinguish two durations:
- **Analysis duration:** time the tool actively spends running.
- **Feedback latency:** time from push/commit until the developer receives results.

Feedback latency includes queuing, dependency resolution, building, testing, uploading reports, and waiting on aggregation systems.

Tracking percentiles such as P50 and P95 reveals both typical experiences and slow tail runs. Averages can hide very long runs.

### 5.5. Tool Error Rate

Track run failure rates caused by:
- Analyzer crashes or timeouts.
- Failure to download rule sets.
- Unreachable dependency repositories.
- Runner resource exhaustion.
- Expired credentials or tokens.
- Failed report uploads.
- Plugin incompatibility with JDK or build tools.

Classify errors by cause. A single generic error rate is insufficient to tell whether to fix analyzers, runners, networking, or configs.

### 5.6. Rule/Profile Integrity

Inspection systems must guarantee rules and profiles match expected versions without uncontrolled changes.

Can track:
- Analyzer version.
- Rule set version.
- Quality profile revision.
- Active rule counts by type.
- Newly enabled or disabled rules.
- Exclusion changes.
- Quality gate threshold changes.
- Rule mappings when changing tools.

If finding counts suddenly drop after upgrading an analyzer, inspect the rule profile and scope before concluding code improved.

### 5.7. Evidence Completeness

An inspection run must produce sufficient artifacts proving steps executed:
- Build logs.
- Test reports.
- Coverage reports.
- Static analysis reports.
- Dependency/security reports if mandatory.
- Quality gate results.
- Commit and analysis metadata.

Track the percentage of pipelines producing all mandatory reports. Missing artifacts must be shown as missing evidence, not good results.

## 6. Measurement Reliability: Precision, Recall, and Limits

Inspection systems can produce false positives and false negatives.

- **False positive:** reporting a finding where the real context lacks the described issue.
- **False negative:** missing a real issue that actually exists.

Precision and recall are useful concepts for evaluating a detector when a reliable reference dataset exists:

\[
Precision = \frac{TP}{TP + FP}
\]

\[
Recall = \frac{TP}{TP + FN}
\]

Where TP is true positive, FP is false positive, and FN is false negative.

In practice, teams rarely have complete ground-truth labels for every line of code, so exact repository-wide precision/recall cannot be computed. Reviewed finding samples, security test suites, benchmarks, or known defects can provide bounded evaluations.

### 6.1. False Positive Rate

If an analyzer produces too many wrong findings, developers lose trust and start ignoring critical alerts too. Actions:
- Review finding samples by rule.
- Record reasons for false positives.
- Check frameworks, wrappers, and annotations.
- Improve models or configurations.
- Tune rules only with supporting evidence.
- Monitor trends after changes.

Avoid bulk suppressions without preserving history, as otherwise you cannot tell whether the analyzer improved or simply stopped reporting.

### 6.2. False Negatives and Detection Gaps

False negatives are harder to measure because the system produces no finding. Signals can come from:
- Production bugs missed by analyzers.
- Penetration tests uncovering issues absent from static analysis.
- Incident reviews revealing missing controls.
- Additional test cases exposing defects.
- Audits uncovering unscanned modules or languages.

A missed finding can stem from missing rules, incomplete scope, unsupported language constructs, or incomplete scan inputs.

### 6.3. Do Not Rely on Low Finding Counts Alone

Low finding counts can happen because:
- Code is genuinely better.
- Rules were disabled.
- The analyzer did not run.
- Scope narrowed.
- Reports were not updated.
- Fingerprints or baselines mismatched.
- A new tool detects fewer issue categories.

Read finding counts alongside scan health, rule coverage, report freshness, and configuration history.

## 7. Observing the Inspection System as a Service

If multiple repositories share an inspection platform, operate it like a service with reliability targets.

### 7.1. Components to Observe

- CI schedulers and queues.
- Runners/agents.
- Build tools and plugins.
- Analyzer services.
- Rule/profile registries.
- Dependency repositories.
- Report storage.
- Dashboards/APIs.
- Webhooks or status check integrations.
- Secrets and credentials used for analysis.

Each component can fail differently. For instance, a scanner finishes successfully yet report upload fails; the pipeline still has scan logs, while the PR receives no result. Observe both processing steps and data transport paths.

### 7.2. Logs, Metrics, and Traces

**Logs** explain a specific run: commands, tool versions, errors, and report paths.

**Metrics** reveal trends: completion rates, durations, error rates, queue times, and missing reports.

**Traces or correlation IDs** link a PR to its CI run, analyzer execution, report upload, and status check.

Establish a shared correlation ID or metadata set so teams can trace from a PR to each component without guessing.

### 7.3. Health Checks and Readiness

Health checks should distinguish:
- Service process is alive.
- Service is ready to accept analyses.
- Rule/profile registry is reachable.
- Report storage is operational.
- Credentials are valid.
- Essential dependencies are ready.

An endpoint returning 200 does not prove the entire scan pipeline works. Readiness checks should verify dependencies essential for real work.

## 8. Building a Two-Dimensional Dashboard

A good dashboard separates code quality and inspection-system health into distinct groups while linking them to investigate the same analysis run.

### 8.1. Code Quality Panel

| Category | Suggested Metrics | Interpretation |
|---|---|---|
| Correctness | New bugs, bugs by severity, recurrence | Behavioral risk level |
| Security | Vulnerabilities, pending hotspots, dependency risks | Security risk and review status |
| Testing | Line/branch coverage, test failures, mutation signals | Testing evidence |
| Maintainability | Duplication, complexity, code smells | Cost to understand and change |
| Debt | Debt items, debt age, principal/interest | Technical debt and priorities |
| Trend | New findings, resolved findings, regressions | Quality changes over time |

### 8.2. Inspection Health Panel

| Category | Suggested Metrics | Interpretation |
|---|---|---|
| Execution | Completion rate, tool error rate | Did scans complete successfully? |
| Scope | Module/file/test scope coverage | Was sufficient scope inspected? |
| Freshness | Report age and commit SHA match | Do results belong to current revision? |
| Speed | Queue time, analysis duration, feedback latency | Do developers get timely results? |
| Configuration | Analyzer/profile/rule versions, exclusions | Is measurement stable and controlled? |
| Evidence | Required report completeness | Are sufficient artifacts present to conclude? |
| Reliability | Retry rate, flaky jobs, upload failures | Are results consistent? |

### 8.3. Sample Combined Dashboard

| Illustrative Metric | Value | Interpretation |
|---|---:|---|
| New-code quality | Pass | No confirmed blockers |
| Inspection health | Insufficient | One module was not scanned |
| New-code coverage | 84% | Illustrative example |
| Scan completion | 95% | Illustrative example |

*Values merely illustrate how to present both metric groups; they are not from a real repository.*

The dashboard above highlights a crucial scenario: new-code quality may pass across executed checks, yet overall inspection lacks enough scope for a firm conclusion. Overall status should reflect both facts.

## 9. Reporting by Commit, PR, Branch, and Repository

Each reporting level answers a different question.

### 9.1. Commit Report

Commit reports tell:
- Which SHA was checked.
- Which build/test/analyzers ran.
- New findings and metric deltas.
- Which reports were produced.
- Whether results are complete and fresh.

Never reuse an older commit's report for a new commit just because the diff is small.

### 9.2. PR Report

PR reports should separate:
- New findings in the change.
- Related existing findings.
- Coverage on new code or diff.
- Quality gate.
- Merge result status if applicable.
- Inspection health: which mandatory jobs ran, which failed or are missing.

A PR can pass the code quality gate while having incomplete inspection health. The UI should show them separately rather than collapsing into a single green checkmark.

### 9.3. Branch Report

Branch reports track:
- Cumulative new-code quality.
- Existing technical debt.
- Finding trends.
- Coverage and complexity by module.
- Analyzer and profile health.
- Stale reports or failed jobs.

### 9.4. Repository/Portfolio Report

Across multiple repositories, avoid comparing raw absolute numbers when sizes and scopes differ. Normalize using:
- Finding rates per lines of code or module, where appropriate.
- Percentage of scope scanned.
- Pipeline completion rate.
- Severity and exposure levels.
- Finding age.
- Trends over time.

Do not rank teams by lowest finding counts. A team running thorough analyzers may report more findings than a team without enough rules enabled.

## 10. Example: Green Dashboard While the Scanner Missed a Module

A repository has 12 modules. CI reports Quality Gate Passed, 88% coverage, and zero blockers. However, a new module `BillingAdapter` was not added to the analyzer configuration and is absent from the report.

### 10.1. What Happened?

- Build and unit tests for the module still ran.
- Static analyzer scanned only 11 modules.
- Coverage report excluded `BillingAdapter` sources.
- Dashboard aggregated results from the present modules.
- Quality gate lacked a scope-completeness condition.

Code quality looked healthier than reality because measurement scope was incomplete.

### 10.2. How to Detect It

Compare the module list in the build graph with the module list in the analysis report. Check:
- Was the new module added to project configuration?
- Were source roots recognized?
- Did an exclusion pattern accidentally cover the directory?
- Did the report log warnings about skipped files/modules?
- Does the quality gate include a scope-completeness condition?

### 10.3. How to Fix It

1. Add the module to analyzer configuration.
2. Verify source roots and language versions.
3. Re-run analysis on the same commit.
4. Confirm `BillingAdapter` appears in the report.
5. Verify coverage and findings aggregate accurately.
6. Update the gate to catch missing modules in future runs.
7. Save the new analysis metadata and configuration.

After fixing, finding counts may jump. That does not mean code quality just dropped; the system simply started seeing previously missed code.

## 11. Example: Unchanged Code Yet Findings Dropped After a Tool Upgrade

A team upgrades an analyzer from an older version to a newer one. Code smells drop by 30% even though the commit and source tree did not change.

Do not conclude the team improved code quality. Check:
- Which rules changed or were removed?
- Did the quality profile change?
- Did default thresholds differ?
- Were exclusions broadened?
- Did metric calculation formulas change?
- Did fingerprint changes prevent matching?
- Did the new analyzer reduce false positives or miss findings?

If newer rules are more accurate and eliminate false positives, reporting reliability improved without code changes. If scan scope narrowed, lower counts may reflect lost observability.

Store tool and profile versions to explain shifts over time.

## 12. Setting Quality Gates That Account for Inspection Health

Quality gates should evaluate code and verify data is fit for decision-making.

### 12.1. Code Quality Gates

Examples:
- Zero new confirmed severe vulnerabilities.
- Mandatory unit/integration tests pass.
- New-code coverage meets agreed threshold.
- No duplication increase beyond policy.
- Zero new blocker findings.
- Required reviews completed.

### 12.2. Inspection-Health Gates

Examples:
- Mandatory analyzers completed.
- Expected module/file scope inspected.
- Reports match the exact commit SHA.
- Coverage and test reports exist.
- Rule profile revision is valid.
- No mandatory jobs in error or stale state.
- No critical tasks skipped outside policy.

### 12.3. Combined Decision

Use a matrix:

| Code Quality | Inspection Health | Interpretation | Action |
|---|---|---|---|
| Pass | Healthy | Sufficient evidence shows gate passed | Proceed per policy |
| Fail | Healthy | Trustworthy measurement detected issues | Fix findings or follow handling process |
| Pass | Unhealthy | Insufficient evidence to conclude | Restore scan or use controlled exception workflow |
| Fail | Unhealthy | Known code issues and missing measurement | Address confirmed risks while restoring inspection |

Some security or safety checks may require blocking merges when inspection health fails because safety cannot be proven. If the organization has an emergency waiver process, waivers must record approver, scope, expiry, and remaining evidence.

Never call Pass/Unhealthy "quality pass." A more accurate phrasing is "code conditions evaluated as pass; inspection incomplete."

## 13. Managing Scan Scope and Exclusions

Scope is one of the biggest causes of misleading reports.

### 13.1. What Must Be Defined

- Source roots.
- Test source roots.
- Generated code.
- Third-party code.
- Modules or subprojects.
- Languages and language versions.
- Branch/PR diffs.
- File patterns and exclusions.
- Compiled code unrecognized by analyzers.

### 13.2. Intentional Exclusions

Auto-generated or third-party code can be excluded when policy allows. Each exclusion needs:
- Reason.
- Narrow scope.
- Owner.
- Review date if temporary.
- Alternative verification if that area still carries risk.

Never widen exclusions to make metrics look nicer or silence inconvenient findings.

### 13.3. Checking Scope Drift

Scope drift happens when analyzed scope changes unintentionally over time. Examples:
- New directory not added.
- Build module renamed.
- New source set not scanned.
- File patterns stop matching.
- A new profile excludes broader packages.
- An analyzer loses support for a language.

Compare actual scanned scope against repository inventory and alert whenever new modules or source roots are missing from measurement.

## 14. Data Freshness and Consistency

Reports are usable only when data matches the right revision and was generated under known configurations.

### 14.1. Minimum Metadata

Each analysis should log:
- Repository and project key.
- Branch or PR.
- Commit SHA.
- Target SHA/merge SHA if applicable.
- Analysis ID.
- Start and finish timestamps.
- Analyzer version.
- Rule/profile revision.
- Build tool and JDK.
- Scope and exclusions.
- Report artifact locations.
- Step-by-step results.

### 14.2. Detecting Stale Reports

A report is stale when it no longer represents the revision under evaluation. For example, a PR received a new commit while the dashboard still displays coverage from the prior commit.

Compare SHAs instead of relying solely on timestamps. A freshly uploaded report tied to the wrong commit is still invalid data.

### 14.3. Reproducing Results

When a metric shifts unexpectedly, the team needs to be able to re-run with identical:
- Commit.
- Tool version.
- Rule profile.
- Dependency resolution.
- JDK.
- Build arguments.
- Scope.

Not all analyzers are strictly deterministic, yet saving metadata helps explain differences and locate sources of variance.

## 15. Assigning Ownership

Code quality and inspection health have overlapping owners whose responsibilities are not identical.

| Role | Code Quality Responsibility | Inspection Health Responsibility |
|---|---|---|
| Developer | Fix findings, write tests, uphold contracts | Check reports on authored commits, report pipeline errors |
| Repository maintainer | Set code standards and review debt | Keep scope, build configs, and required checks accurate |
| Quality/platform owner | Define metrics and gates | Operate analyzers, profiles, integrations, and dashboards |
| Security owner | Assess vulnerabilities and risk | Ensure security scans and rule coverage fit needs |
| CI/platform engineer | Support builds and tests | Runners, caches, queues, artifacts, and reliability |
| Engineering lead | Prioritize quality improvements | Monitor feedback reliability and invest in tooling |

Without clear ownership, teams may endlessly fix findings while nobody notices the scanner dropped a module; or the platform team fixes pipelines while nobody owns code remediation.

## 16. Common Mistakes When Reading Reports

| Misinterpretation | Why It Is Wrong | Proper Interpretation |
|---|---|---|
| Zero findings means good code | Scanner might not have run or scope was incomplete | Check scan completion and scope |
| Green quality gate means everything was checked | Gates evaluate only configured conditions | Inspect conditions, reports, and metadata |
| High coverage proves good tests | Tests might lack meaningful assertions | Review tests and mutation signals where suitable |
| Fewer findings means debt dropped | Rules, scope, or tool versions may have changed | Compare across matching configs and revisions |
| Analyzer error means code failed | Tool failure does not prove code defects | Record Error/Incomplete and restore scans |
| Analyzer errored yet pipeline passed is fine | Missing evidence for a mandatory check | Never convert missing evidence into Passed |
| Slow pipeline metrics mean poor code quality | Duration describes the inspection system | Track inspection health separately |
| 100% scope coverage means all risks caught | Rules may not support a specific issue class | Check rule coverage and detector limits |
| Fewer false positives means fewer false negatives | No such guarantee exists | Use benchmarks and defect history |
| Portfolio dashboards can rank by finding count | Repositories differ in size and scope | Normalize and display inspection health |

## 17. Checklist for Reading Trustworthy Quality Reports

- [ ] Separate code quality metrics from inspection-system health metrics.
- [ ] Know the analyzed repository, branch, PR, and commit SHA.
- [ ] Confirm mandatory analyzers completed.
- [ ] Check scope across modules, source roots, and languages.
- [ ] Review exclusion lists and justifications.
- [ ] Confirm test tasks and integration tests executed.
- [ ] Confirm coverage reports match the right commit and scope.
- [ ] Check rule/profile revision and analyzer version.
- [ ] Verify report freshness and stale flags.
- [ ] Distinguish Passed, Failed, Error, Incomplete, and Skipped.
- [ ] Read findings by severity, priority, and evidence.
- [ ] Do not treat low finding counts as the sole conclusion.
- [ ] Track false positives, false negative signals, and recurrence.
- [ ] Track completion rate, duration, error rate, and feedback latency.
- [ ] Link logs, reports, analysis IDs, and commits for investigation.
- [ ] Assign owners for code remediation and the inspection platform.
- [ ] Quality gates include conditions for evidence completeness.
- [ ] Have a workflow for handling unhealthy inspection states.
- [ ] Compare trends under identical metric definitions and scopes.
- [ ] Record analyzer, profile, and exclusion changes to explain shifts.

Code quality and inspection-system health are two axes that must be tracked in parallel. Coverage, duplication, complexity, and findings describe source code within the analyzed scope; completion rate, scope coverage, report freshness, error rate, and evidence completeness show whether measurements are trustworthy. When dashboards separate the two groups, tie reports to the exact commit, publish scope and configuration, and never treat missing evidence as Passed, teams make decisions based on proof rather than false comfort from a green badge or low finding counts.
