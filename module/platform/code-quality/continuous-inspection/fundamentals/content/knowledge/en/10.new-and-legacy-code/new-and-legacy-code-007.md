# Preventing New Violations While Incrementally Resolving Existing Debt

Many projects have codebases developed over a long period. They may contain old issues, incomplete tests, duplicated code, complex functions, or inconsistently applied analysis configurations. If teams require every historical issue to be fixed before continuing development, they may have to halt many valuable changes. Yet if they ignore all analysis results simply because the codebase already has too many warnings, quality debt will continue to accumulate.

A practical operating model is protecting the quality of **new code** in every commit and pull request while planning remediation for **legacy code** according to risk and capacity. This approach is commonly called the "Clean as You Code" principle: every new change must meet agreed quality standards, while backlog debt is improved step by step with clear ownership and evidence of progress.

The goal is stopping quality debt from growing, preserving room for teams to keep shipping, and steadily reducing old issues without turning the entire repository history into an unreachable blocker.

## 1. Distinguishing New Code from Legacy Code

**New code** is the modified scope brought into evaluation for an analysis run. Depending on the tool, this scope may be determined by a pull request diff, comparison against a target branch, changes since a release milestone, or a configured time period.

**Legacy code (or existing code)** is what existed prior to the chosen comparison point. Legacy code is not necessarily poor-quality code. It is simply code falling outside the "new code" scope of the current evaluation. Code written long ago that was just substantially edited may become part of new code depending on how the tool determines changes.

| Concept | Meaning in the Workflow | Example |
| --- | --- | --- |
| New code | Changes evaluated under new quality conditions. | Lines added in a pull request or code changed since the baseline. |
| Existing/legacy code | Code outside the current new-code period or diff. | Modules existing before the project adopted a quality gate. |
| New issue | A finding newly appearing in new code or the current analysis per the tool's matching rules. | An unsafe error-handling branch added in a pull request. |
| Existing issue | A pre-existing finding or one outside the new-code scope. | An old high-complexity function not yet modified. |
| Technical debt | Work required to address accumulated quality or design issues. | Refactoring hard-to-maintain modules, adding missing tests, removing duplicated logic. |

Do not equate "new code" with "only newly created files." When editing an existing file, one tool may count only changed lines; another may count the whole file or related code block. Exact detection depends on product and configuration. Teams must know which baseline and classification rules CI uses.

## 2. Why Protect New Code First?

If every pull request adds a few issues, total quality debt grows over time. New issues are usually easier to fix because the author of the change still understands the goal, scope, and context. Fixing them immediately also avoids having other code depend on a flawed implementation.

Protecting new code establishes a clear boundary:

- New changes must not introduce severe violations per project policy.
- New code needs appropriate testing and must meet agreed coverage conditions.
- New duplication and complexity remain within reasonable limits.
- New security issues and latent bugs are resolved before integration.
- Any exceptions have clear rationale, an owner, and a defined scope.

Once the team stops adding new debt, time and capacity can go toward resolving legacy debt. Without this boundary, every edit to legacy code risks adding another issue, leaving total maintenance volume unabated.

## 3. Choosing a Baseline to Define New Code

The baseline is the reference point used to determine what counts as new code. This configuration is crucial because it affects new issues, coverage, duplication, and quality gate outcomes.

Common baseline definitions:

| Method | Scope Treated as New | Suitable When |
| --- | --- | --- |
| Pull request diff | Changes relative to target branch or merge base. | Wanting direct feedback on each pull request. |
| Reference branch | Differences between the analyzed branch and a reference branch. | Teams have a stable integration branch and need continuous comparison. |
| Previous version/release | Changes since a prior version or release milestone. | Wanting to track quality of work since the latest release. |
| Fixed date/period | Code changed since a chosen date or time window. | Projects needing a specific start date for an improvement phase. |

Each option carries a different interpretation. A pull request diff focuses on changes pending integration; a release baseline covers work since the last release; a fixed date can cause the same file to shift from new code to legacy code as time passes.

### 3.1. Criteria for Choosing a Baseline

When choosing a baseline, consider:

1. **Development cadence:** does the team merge frequently or follow long release cycles?
2. **Branching model:** is there a stable main branch, release branches, or multiple integration branches?
3. **Control objective:** protecting individual pull requests or tracking quality of all changes since a release?
4. **Traceability:** does CI have sufficient Git history, merge base, and metadata to compute the diff?
5. **Stability:** could the baseline shift unexpectedly between runs?
6. **Visibility:** can reviewers clearly see which findings belong to new code vs. pre-existing issues?

For pull request workflows, comparing against the target branch typically ties quality conditions to the pending change. If the tool uses a different baseline style, document it clearly and validate behavior with a sample pull request.

### 3.2. Keeping the Baseline Consistent

If the baseline is missing, points to the wrong branch, or shifts unexpectedly, the system can misclassify old issues as new or miss issues in the diff. Ensure:

- CI checks out the exact commit with sufficient Git history as required.
- Pull request and target branch metadata are passed accurately.
- Merge base is computed via a consistent SCM mechanism.
- Re-running the same revision does not alter the baseline.
- Reports record the base revision or new-code period definition.

When changing the baseline, record the timestamp and reason. Never silently alter the baseline just to make a quality gate pass.

## 4. Setting Quality Gates Focused on New Code

Quality gates turn analysis results into pass/fail criteria deciding whether a change meets quality standards to proceed. To apply the new-code approach, gates should focus on conditions verifiable on new code.

An illustrative gate may include:

| Condition on New Code | Illustrative Policy | Meaning |
| --- | --- | --- |
| Severe new issues | Zero new Blocker/Critical issues per project classification. | Prevents major defects or risks from entering main. |
| Coverage | Meets minimum threshold set by the team. | Encourages testing newly modified behavior. |
| Duplication | Does not exceed project threshold. | Limits copying of new logic. |
| Complexity | Introduces no new functions or structures exceeding agreed limits. | Keeps control flows readable and maintainable. |
| Security findings | Resolves new vulnerabilities covered by mandatory policy. | Prevents adding security risks. |

Specific thresholds must match the project's technology, risk, and testability. No single coverage, duplication, or complexity number fits all systems. Example values are not universal standards.

Quality gates should distinguish:

- **Metric value:** actual numbers from the analysis run.
- **Gate condition:** thresholds and rules used to accept or reject.
- **New code scope:** baseline and set of files/lines included in evaluation.

A gate can fail even when build and tests succeed. Conversely, a passing gate only confirms configured conditions were met; it does not prove the program is defect-free. Code review, functional testing, and security assessment remain necessary.

## 5. Handling New Code in a Pull Request Workflow

A control loop can be implemented as follows:

~~~text
Developer makes changes
          |
          v
Run fast local checks
          |
          v
Commit and create/update pull request
          |
          v
CI checks out commit and determines baseline
          |
          v
Build + test + coverage + static analysis
          |
          v
Classify new issues vs. existing issues
          |
          v
Evaluate quality gate on new code
          |
       +--+--+
       |     |
     Pass   Fail
       |     |
       v     v
   Review   Fix findings / add tests
       |     |
       v     +------> CI re-runs
   Merge
       |
       v
Monitor legacy code and quality debt plan
~~~

CI must generate reports from the exact revision, then compare against the baseline to classify findings. When a gate fails, the report should clearly show which conditions failed and which issues belong to new code. The developer fixes them, pushes a new commit, and lets the pipeline re-evaluate.

If a scanner only reports total issues without distinguishing new from old, verify baseline integration or use SCM diff reporting to assist classification. Do not enforce a blocking gate before scope can be determined reliably.

## 6. Classifying and Managing Legacy Quality Debt

Legacy code may contain hundreds or thousands of findings. Do not process them simply in the order they appear on a dashboard. Classify them by nature, risk, scope, and impact.

### 6.1. Common Debt Categories

| Debt Category | Symptoms | Handling Direction |
| --- | --- | --- |
| Potential bugs | Missing branches, weak null handling, inconsistent state. | Reproduce, assess impact, and fix by risk level. |
| Vulnerabilities | Data flows or configs creating security weaknesses. | Prioritize by exploitability, exposure, and affected data. |
| Code smells | Hard-to-read functions, unclear responsibilities, weak exception handling. | Refactor when context and protective tests exist. |
| Low coverage | Missing tests for critical modules or business flows. | Add tests by risk, starting with critical paths. |
| Duplication | Similar logic across multiple places. | Confirm whether copies share meaning before extracting shared logic. |
| High complexity | Functions with many branches or deep nesting. | Split responsibilities, clarify conditions, preserve behavior with tests. |
| Outdated dependencies | Unsupported packages or open advisories needing review. | Inspect dependency graph, upgrade, and run compatibility tests. |
| Weak configuration | Overly broad permissions, unsafe environment settings, missing pipeline checks. | Adjust policies and verify in appropriate environments. |

### 6.2. Prioritizing by Risk and Feasibility

Not every legacy issue has low priority. A severe vulnerability in legacy code may still need immediate fixing even if it is outside the current pull request diff.

When ranking work, examine:

- Severity and consequences if triggered.
- Likelihood of activation or exploitation.
- Component exposure.
- Affected data, permissions, and services.
- Module usage across the product.
- Reproducibility and finding confidence.
- Fix cost, change scope, and testability.
- Alignment with upcoming roadmap work.

A simple priority matrix:

| Priority | Suggested Criteria | Response |
| --- | --- | --- |
| P0 - Urgent | Exposed security risk or critical bug with major impact. | Create urgent work item, coordinate with owner, handle via incident/security process. |
| P1 - High | Defect affecting key business flows or dependency with significant risk. | Schedule in the nearest sprint or time-bound fix plan. |
| P2 - Medium | Maintainability, coverage, or complexity issues raising change cost. | Plan alongside upcoming work on the related module. |
| P3 - Low | Minor issues with small impact or easy cleanup when touching that area. | Log in backlog and address opportunistically. |

This is an illustrative grouping. Teams must define concrete criteria and designate who can adjust priorities.

## 7. Building an Actionable Quality Debt Backlog

Scanner dashboards show detected issues; a backlog turns them into owned, scheduled work. A good backlog item should include:

- Finding ID or rule ID and link to the original report.
- Affected module, file, or component.
- Root cause description and evidence.
- Risk level, priority, and rationale.
- Owning person or team.
- Expected fix scope and definition of done.
- Required tests or verification steps.
- Dependencies on other work.
- Deadline or review milestone.

Avoid creating vague tickets like "reduce technical debt" with no scope. Break items down small enough to review, estimate, and verify. If multiple findings share one root cause, group them into a single root-cause task while listing all covered findings to avoid incomplete closures.

### Example Backlog Item

~~~text
Title:
Reduce complexity in BillingService fee calculation flow

Scope:
Billing module, total fee calculation and discount application functions

Evidence:
- Several functions exceed internal complexity threshold
- Multiple exception-handling branches and discount conditions
- Existing tests do not cover enough boundary cases

Actions:
- Add tests for key business branches
- Extract discount policy application where boundaries are clear
- Preserve current fee calculation results

Definition of Done:
- Regression and boundary tests pass
- Findings resolved or documented justification reviewed
- Complexity re-measured under the same configuration
~~~

This template keeps work focused on behavior and evidence rather than just lowering a number.

## 8. Combining Legacy Debt Remediation with Ongoing Work

An effective way to reduce legacy debt is fixing related issues while the team is already modifying that area of code. When context is fresh and suitable tests exist, fix costs are usually lower than returning months later.

Apply these rules:

1. When editing a function, fix severe directly related issues if scope and risk allow.
2. When adding features to a low-coverage module, add tests for new flows and impacted old paths.
3. When editing duplicated logic, verify whether copies share business meaning and evolve together.
4. When upgrading dependencies, check modules calling modified APIs and update corresponding tests.
5. When touching deployment config, remediate related risky settings if verifiable safely.

Do not expand every pull request into a large refactoring project. Fix scope should stay proportional to the goal, testability, and regression risk. If legacy debt lies outside the change scope, log it in the backlog and schedule it separately.

## 9. Strategies for Incrementally Improving Legacy Code

### 9.1. Prioritize High-Risk Areas

Focus on modules with frequent changes, production defects, sensitive data, or critical dependencies. Rarely changed, low-impact areas can wait unless security or compliance risks demand immediate resolution.

### 9.2. Pick Small, Measurable Goals

Examples:

- Add tests for refund-handling branches in the payment module.
- Reduce the number of functions exceeding complexity thresholds in a specific component.
- Remove a verified duplication group sharing identical business logic.
- Upgrade a dependency with an advisory affecting runtime.
- Fix open blocker issues in a high-exposure module.

Every goal needs a scope, owner, baseline evidence, and completion criteria.

### 9.3. Allocate Intentional Capacity

Teams can dedicate a portion of sprint capacity to quality debt work, or set targets by module and milestone. Specific percentages depend on debt levels, product pressure, and operational risk. What matters is that improvement work appears in plans and undergoes review like any other work.

### 9.4. Apply the "Ratchet" Principle

A ratchet is a mechanism preventing quality from sliding backward after each improvement. Once the team clears a portion of debt, updated conditions lock in that result as the new minimum bar for subsequent changes.

For example, after raising new-code coverage to an agreed threshold, the gate enforces that threshold for future pull requests. Once a legacy module is cleaned of a rule group, the team can enforce those rules for that module.

Do not set ratchets based on unstable metrics or unverified scopes. If metric definitions or baselines change, revalidate conditions before enforcing them as guardrails.

## 10. Managing Exceptions When Legacy Code Cannot Be Fixed Immediately

Sometimes an old finding cannot be fixed right away due to dependencies, missing tests, compatibility constraints, or prohibitive change cost. Temporary exceptions may be accepted if risk has been assessed and someone owns it.

A controlled exception should state:

- Specific finding or rule ID.
- Reason it cannot be fixed immediately.
- Evidence of triggerability and impact.
- Active mitigations.
- Approver and responsible team.
- Exception scope, avoiding spillover into new code.
- Expiration date or review date.

Do not use directory-wide suppressions to dodge a group of old issues if doing so also hides new findings. If supported by the tool, scope exceptions to existing findings or use baseline/accepted states traceably. Re-check after every scanner upgrade to confirm exceptions remain properly scoped.

## 11. Tracking Progress Without Distorting Metrics

To know whether quality debt is genuinely shrinking, observe multiple angles:

| Tracked Metric | Question |
| --- | --- |
| New issues per pull request | Is the team continuing to introduce new problems? |
| Gate pass rate | Do changes meet new quality conditions? |
| Backlog issues by severity | Is severe risk in legacy code decreasing or growing? |
| Issue age | How long have issues existed and are they being delayed? |
| Issues resolved per period | Is the backlog shrinking through actual work? |
| Coverage by module | Are critical areas gaining test evidence? |
| Duplication and complexity by module | Are hard-to-maintain components improving? |
| Active exceptions | How many risks are temporarily accepted and nearing expiration? |

Distinguish genuinely fixed issues from issues that disappeared due to rule, exclusion, or source-scope changes. When scanners or profiles change, mark discontinuities in metric series and compare under matching configurations when needed.

Do not report only that total issue count dropped. Totals can fall because rules were turned off or files were excluded. Inspect status history, diffs, analysis configs, and verified findings.

## 12. Example: Applying a New-Code Policy in a Codebase with Legacy Debt

Suppose a service has grown over many years. Full repository analysis reveals:

- Several old modules have low coverage.
- Many legacy functions exceed complexity thresholds.
- Duplication exists across data-processing classes.
- Some maintainability issues have persisted for a long time.
- New pull requests still need to merge regularly to meet product needs.

The team rolls out in steps:

1. **Measure current state:** record analysis, baseline, profile, scanner version, metrics, and issue list by module.
2. **Set new-code baseline:** use pull request diff against target branch to classify new changes.
3. **Configure gate:** require zero severe new issues, team-threshold new-code coverage, and new duplication/complexity within limits.
4. **Trial run:** test the gate on representative pull requests, verifying new/old issues classify accurately.
5. **Enforce:** make the gate a required check once the team understands results and fixes config issues.
6. **Build legacy backlog:** group issues by module and cause, prioritizing security risks, behavioral bugs, and frequently changed areas.
7. **Allocate improvement capacity:** each sprint pick small backlog items, add tests, and fix related issues.
8. **Re-measure:** compare results across matching scope and profile; record resolved issues and active exceptions.

Over time, new pull requests maintain quality standards while legacy areas improve on schedule. The team can extend mandatory rules to cleaned modules, creating targeted ratchets instead of imposing an unrealistic global threshold immediately.

## 13. Common Mistakes When Managing New and Legacy Code

**Treating all old issues as unimportant:** severe vulnerabilities or bugs can still have major impact even outside the diff. Prioritize by real risk.

**Blocking every pull request over all historical debt:** teams stall if gates treat all legacy issues like new violations. Define baselines and gate conditions for new code alongside a separate legacy plan.

**Unstable baselines:** issues get misclassified across runs. Pin target branches, revisions, and SCM metadata.

**Focusing solely on coverage percentages:** percentages can climb due to scope changes or smaller denominators. Inspect actual lines/branches and real tests.

**Editing excessive legacy code in one big pull request:** broad scope raises regression risk and slows review. Split by module and behavior.

**Using broad suppressions to turn gates green:** new findings can get masked. Restrict exceptions, log reasons, and set review dates.

**No backlog owner:** quality debt sits on dashboards without turning into work. Assign modules, owners, and definitions of done.

**Measuring progress by falling issue count without checking config:** counts can drop because rules or scopes changed. Archive configs and verify fixed findings.

**Enforcing ratchets too early:** new gates might rely on incomplete data or wrong baselines. Pilot, verify scope, and communicate before enforcing.

## 14. Checklist for Implementing a New and Legacy Code Policy

- [ ] Team understands the active new-code definition and baseline.
- [ ] CI analyzes the exact commit, target branch, and pull request metadata.
- [ ] Reports distinguish new findings from pre-existing issues.
- [ ] Quality gates focus on appropriate new-code conditions.
- [ ] Coverage, duplication, and complexity thresholds are justified and explained.
- [ ] Gate has been tested on representative pull requests.
- [ ] Legacy issues are classified by type, severity, module, and risk.
- [ ] Legacy backlog has owners, priorities, and definitions of done.
- [ ] Severe legacy risks have an appropriate urgent handling process.
- [ ] Exceptions have evidence, approvers, scope, and review dates.
- [ ] Capacity is planned for quality debt improvement.
- [ ] Metrics are compared under consistent definitions, scopes, and profiles.
- [ ] Ratchets are applied only once data and conditions stabilize.
- [ ] Progress reports distinguish real fixes from analysis config changes.

When new code is protected by quality gates and legacy code is managed through a prioritized backlog, teams improve quality with every change. New violations are stopped early, backlog debt shrinks with evidence, and the main branch stays ready to integrate, test, and release.
