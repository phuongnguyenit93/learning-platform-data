# Distinguishing Fast Local Checks from Full CI Verification

In a continuous code quality inspection workflow, local checks and verification in the continuous integration (CI) system serve the same goal: detecting issues early and maintaining stable code quality across every commit, pull request (PR), and release. The two check layers have different scopes and roles. Local checks give developers fast feedback while writing code; CI provides repeatable, consistent results and serves as a shared basis for deciding whether a change may be merged.

A good workflow combines both layers. Cheap, easily detected errors should be fixed right on the developer's machine. Checks requiring a clean environment, full project configuration, test reports, or coordination across multiple components should be verified in CI. Both must share the same rules, quality profiles, and metric calculation methods so results do not conflict.

## 1. Two Check Layers Address Two Different Needs

**Fast local checks** are the set of steps a developer proactively runs on their own machine before committing or while fixing bugs. The scope typically focuses on modified files, affected components, and related tests. The goal is to shorten the feedback loop: fix a formatting mistake, a rule violation, or a failing test while the change context is still clear.

**Full verification in CI** runs automatically on events such as pushing commits, opening or updating a PR, or merging into the main branch. CI pulls source code into a controlled environment, installs dependencies from locked configurations, executes build and test steps per project policy, collects quality reports, and evaluates the quality gate. Results are published on the commit or PR so the whole team relies on a single source of truth.

| Aspect | Fast local checks | Full verification in CI |
|---|---|---|
| Timing | During development, before commit, or before push | After push, when a PR is created/updated, and at integration milestones |
| Scope | Modified files, related tests, partial analysis | Scope defined by the pipeline: build, tests, analysis, and reports for the project or affected components |
| Environment | Individual developer's machine and configuration | Automated, standardized, and recorded environment |
| Feedback speed | Fast, usually running only necessary steps | May take longer due to more steps and broader scope |
| Repeatability | May vary due to tool versions, dependencies, or machine setup | Higher when the pipeline locks versions and input configurations |
| Role | Helps the author self-correct early | Verifies against shared policy and provides grounds for integration decisions |
| Output | Supporting information for the developer | Check status saved and displayed on PR/commit; may be mandatory to merge |

Local checks do not replace CI because personal machines may lack environment variables, supporting services, test data, or exact tool versions. Nor should CI be the first place a developer learns of a simple mistake: if a formatting or syntax error can be caught in seconds, push that step close to where code is written.

## 2. Which Checks Should Be Shifted to the Local Machine?

Prioritize steps with low cost, clear output, and independent execution. A local check cycle typically includes:

1. **Code formatting:** run a formatter or format-check mode to catch differences in whitespace, line breaks, and presentation conventions.
2. **Lint and basic rules:** check syntax, language conventions, unused imports, obvious bugs, and short-running static rules.
3. **Modified code analysis:** if supported by the tool, analyze only affected files or modules to spot code smells, complex conditional branches, or new duplicated blocks.
4. **Targeted testing:** run unit tests and tests close to the modified behavior. When a change affects multiple modules, expand the corresponding test selection.
5. **Re-reading the diff:** review additions, modifications, and deletions; check for leftover code, temporary logs, unintended configuration changes, and error handling.

Not every project can run full quality analysis on a personal machine. If the tool requires an analysis server, token, coverage data, or shared configuration, a wrapper command can be provided for developers to submit local analysis with the same quality profile. If that step is too heavy, keep it in CI and document how to view results.

For example, before committing a small change, a developer can run the formatter in check mode, lint on modified files, and unit tests for the relevant module. If a rule flags a function with too many conditional branches, address it right when writing that function rather than waiting for the PR to be blocked.

## 3. What Does CI Verify?

The CI pipeline must reflect the quality policy agreed upon by the team. Depending on project architecture, a PR pipeline may perform the following steps:

1. Check out the exact commit and configuration of the PR.
2. Install the toolchain and dependencies per declared versions; build in a clean environment.
3. Run required test suites, which may include unit tests, integration tests, and other checks suited to the change.
4. Collect coverage reports from tests and artifacts needed for the analysis tool.
5. Run static analysis according to configured rules and quality profiles; compute or import metrics such as duplication and complexity.
6. Evaluate the quality gate on the selected scope, especially new code.
7. Publish results, links to individual issues, and gate status onto the PR or source code management platform.

CI must validate the inputs and outputs of each step. For example, a job reporting success without generating a coverage report does not prove that coverage meets requirements. The pipeline needs to clearly distinguish between checks that ran and passed, checks that failed, checks that were skipped, or missing data for evaluation.

```mermaid
flowchart TD
    A[Source code change] --> B[Fast local checks]
    B --> C{Local checks pass?}
    C -- No --> D[Fix error and re-run]
    D --> B
    C -- Yes --> E[Commit and push / open PR]
    E --> F[CI: build and run tests]
    F --> G[Collect coverage and analyze code]
    G --> H[Evaluate quality gate]
    H --> I{Gate passes?}
    I -- No --> J[Read issues, fix, and update PR]
    J --> F
    I -- Yes --> K[Eligible per policy to merge]
```

CI can split the pipeline into multiple stages to balance speed and coverage. For instance, PRs run the tests and analysis needed to make merge decisions; the main branch or scheduled runs can execute broader test suites. Even when splitting stages, the team must clearly document which steps are mandatory for PRs and which are supplemental checks.

## 4. How Do Rules, Quality Profiles, and Quality Gates Work Together?

These three concepts serve different functions:

- **Rule** describes a condition or code pattern to detect. Rules may look for potential bugs, unsafe API usage, code smells, hard-to-maintain structures, or violations of project conventions.
- **Quality profile** is the set of rules activated for a language or analysis scope, along with parameters and priorities per tool configuration. The profile determines which issues will be detected.
- **Quality gate** is the set of conditions used to evaluate analysis results. A gate may examine new issues, coverage, duplication, reliability or maintainability ratings, and other metrics supported by the tool.

For example, a quality profile may enable a rule warning against overly complex functions. The analyzer finds an issue in the PR. The quality gate then evaluates configured conditions, such as no new severe issues and meeting new code coverage and duplication thresholds. Rules detect issues; profiles select rules; gates decide whether results meet policy.

Manage these configurations centrally and apply them consistently between local environments and CI. If a developer's machine uses an old profile while CI uses a new one, the same commit can yield two different results. Record scanner, profile, gate, runtime versions, and analysis parameters; update them deliberately and notify the team when changes affect PR outcomes.

## 5. Interpreting Quality Metrics Correctly

### Coverage

Coverage indicates the portion of code executed during testing, commonly expressed via line coverage, branch coverage, or similar measures depending on the tool. Low coverage on new code may indicate the team has not tested enough newly added behavioral branches. However, high coverage does not itself prove tests have strong assertions or adequately cover business cases.

Read coverage alongside specific changes: which lines were not executed, which branches lack tests, and which critical behaviors remain unverified. Coverage thresholds are project policies; for instance, a team may set a minimum threshold for new code, but should not treat one sample number as a universal standard for every system.

### Duplication

Duplication reflects repeated code as detected by the analysis tool. Repeated blocks can raise modification costs: a single business rule changes yet must be updated in multiple places. When addressing it, consider extracting a shared function, module, or configuration. Do not merge blocks that are only superficially similar yet differ in business meaning into an awkward abstraction. Auto-generated code, vendor code, or specialized regions may require scoped exclusion configs with clear rationale.

### Complexity

Cyclomatic complexity generally reflects the number of independent paths in control flow; cognitive complexity estimates how hard it is to read and follow logic. Tools may define and compute these metrics differently. Increasing complexity in new code is a signal to review branch counts, nested conditions, and function responsibilities. Complexity can be reduced by splitting functions by purpose, clearly naming conditions, or separating independent business branches. Do not split functions purely to lower a number if control flow becomes harder to follow.

Treat coverage, duplication, and complexity as evidence for asking questions and driving improvement. No single metric fully represents software quality.

## 6. Prioritizing New Code for Continuous Improvement

In long-lived projects, analyzing the entire codebase may surface many backlogged issues. If every PR is required to fix all legacy technical debt, the team easily loses the ability to ship small changes and struggles to assign accountability for individual PRs. A practical approach is establishing a baseline for existing code and placing stricter conditions on new or modified code.

When using a new-code quality gate, agree on how the baseline is determined, such as the PR's target branch or a reference milestone supported by the tool. Then read results across two scopes:

- **New/modified code:** prioritize addressing issues introduced by the PR, coverage for new logic, and newly introduced duplication or complexity.
- **Legacy code:** record and schedule remediation by risk level, change frequency, and business value. When editing a legacy area, avoid making the modified part's quality worse.

A baseline is not an excuse to ignore critical issues in legacy code. If a high-impact defect is discovered, the team needs to handle it under the appropriate incident workflow or engineering priority, even when the issue falls outside the PR's new code scope.

## 7. Triaging Warnings and Handling CI Results

When CI reports an issue, determine scope and evidence before fixing:

1. **New issue introduced by the change:** open the indicated code location, confirm the context, and fix it in the PR if possible. Re-run relevant checks to confirm the issue is gone.
2. **Pre-existing issue:** check whether it lies within the scope of the change. Record it for remediation under the technical debt plan; if the PR is already modifying that exact area, consider fixing it together to avoid extra overhead.
3. **Inapplicable warning or false positive:** inspect the rule, data, and actual context. Mark as false positive or add a suppression only when there is verifiable technical justification; add a brief note so future readers understand the decision.
4. **Accepted exception:** if it cannot be fixed immediately, assign an accountable owner, reason, affected scope, and review time per team process. Avoid creating broad exceptions that disable the rule for other code areas.
5. **Missing data or unexecuted check step:** resolve the root cause in the pipeline, report configuration, or environment. Do not interpret a missing-data status as a passing result.

Do not look solely at the green or red color of a job. Open the issue details, check which rule triggered it, the impact, relevant lines of code, and which gate condition failed. A gate can fail due to a critical issue, an unmet metric threshold, or a missing input report; each cause requires a different response.

## 8. Designing an Effective Feedback Loop

Teams can apply the following principles so the feedback loop is both fast and trustworthy:

- Put formatter, lint, and targeted unit tests into memorable commands or appropriate hooks to reduce repeated mistakes.
- Keep rule and quality profile configurations consistent; share how to run locally and how to open CI reports.
- Run fast checks first, then let CI perform steps requiring broader environments and scopes.
- Set clear quality gates focused on new code and criteria explainable by real risks.
- Ensure coverage reports and analysis data are generated, stored, and linked to the exact commit; clearly distinguish passed, failed, skipped, and missing-data states.
- Monitor pipeline runtime. If CI is too slow, review duplicate steps, dependency caching, test partitioning, and parallel execution while preserving reliable results.
- Treat gate failures as signals to improve the workflow: which rules fail often, which tests are missing, which metrics decline, and which root causes recur.

The conceptual pipeline configuration example below illustrates only step order; actual step names and syntax depend on the project's CI platform:

```yaml
pull_request:
  steps:
    - checkout_commit
    - install_locked_dependencies
    - format_and_lint_check
    - build_project
    - run_required_tests
    - publish_coverage_report
    - run_static_analysis_with_shared_profile
    - evaluate_quality_gate_for_new_code
```

A change is considered ready to merge when mandatory PR checks are complete, required data is present, and the quality gate passes per team policy. If it fails, the developer uses issue details to fix it, updates the commit, and lets CI re-run on the new revision. After merging, the team continues tracking trends in coverage, duplication, complexity, and new issues to tune rules or improve code areas generating frequent warnings.

## 9. Practical Example

Suppose a PR adds shipping fee calculation functionality. The developer runs local checks and finds the formatter has not been applied and one conditional branch lacks a unit test. They format the code, add tests for the free-shipping case and out-of-service-area address case, and commit.

CI builds successfully and all required tests pass. Still, the analysis report shows the fee calculation function has high complexity due to nested conditionals; new code coverage is also below the threshold set by the team. Consequently, the quality gate fails. The developer reads the issues, extracts service-area determination into a clearly named function, adds a test for the remaining branch, and updates the PR. CI re-runs, recomputing coverage and complexity on the new commit. Once all gate conditions pass, the PR meets quality requirements to be merged.

This example shows that local checks help quickly resolve issues close to coding, while CI verifies changes in a shared environment under common policy. A feedback loop has value only when each warning leads to justified action and post-fix results are re-verified.
