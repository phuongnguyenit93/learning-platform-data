# Choosing Conditions on New Code or Overall Code

## 1. Why Does the Evaluation Scope of a Quality Gate Matter?

A quality gate is a set of conditions used to evaluate code analysis results against an agreed-upon policy. When configuring a gate, the team not only chooses measures and thresholds but also must define **which part of the code is included in the evaluation**.

Two common scopes are:

- **New code:** the portion of code considered new relative to a reference point or according to the platform's change-detection rules.
- **Overall code:** all code within the analyzed scope of the project or branch in the current run.

This choice directly affects the meaning of the results. A long-lived repository may contain many historical issues. If the gate immediately enforces strict thresholds across overall code, most PRs could be blocked even when new changes do not worsen quality. If only new code is evaluated, the team can prevent quality debt from growing while old issues still remain to be managed.

Therefore, the question is not simply which scope is better. The team needs to pick a scope that fits the repository's age, current baseline, product risk level, and the team's capacity for remediation. Also keep in mind that definitions of new code and measures can vary across analysis platforms.

## 2. Understanding New Code and Overall Code Properly

### 2.1. New code is not just new files

New code is usually source added or changed after a reference milestone. It can include:

- New files added to the repository.
- New lines of code inserted into existing files.
- Lines modified or replaced as detected by the platform.
- Certain changes counted in PR scope when compared against the target branch.

As a result, editing an old file can still produce new code. Conversely, a new file that falls outside the analysis scope or is excluded by configuration may not appear in the measures.

Tools determine new lines in different ways. Some rely on the diff against the target branch; others use a date milestone, version, or reference branch. Some classify added, modified, and moved lines using their own algorithms. Read the platform documentation to know for sure.

### 2.2. Overall code is the full scope of the analysis run

Overall code typically includes all code currently within the analyzed scope of the project or branch, covering both previously written code and newly added code. It reflects the overall state based on data collected by the scanner.

This scope is useful for monitoring the health of the entire repository or a critical component. However, overall metrics can be dominated by long-standing technical debt, making it hard for the team to see the impact of a small PR.

### 2.3. New code and overall code answer two different questions

| Scope | Core question | Management value |
|---|---|---|
| New code | Does the current change introduce issues into the system? | Prevents quality debt from growing and sets a standard for PRs |
| Overall code | What is the current quality state of the entire scope? | Tracks existing debt and overall risk level |

The two scopes complement each other. New code helps control incoming changes; overall code helps reveal the condition of the software assets being maintained.

## 3. The Baseline Determines What Counts as New Code

To evaluate new code, the platform needs a reference point (baseline). The baseline defines the starting point for comparison and classification of new code.

Common baseline definitions include:

| Baseline method | How it works | Common use cases |
|---|---|---|
| Reference branch | Compares the analyzed branch against a base branch, usually the main branch | PRs and feature branches |
| Previous version | Compares against a previously recorded release or version milestone | Versioned release projects |
| Specific date | Treats changes after a chosen date as new code | Starting to enforce policy from a point in time |
| Manual milestone or custom config | Uses a commit or milestone set by the team if supported by the platform | Controlled baseline transitions |

Naming and support depend on the tool. Do not assume all platforms offer the exact same options.

### 3.1. Reference-branch baseline

For PRs, the tool can compare the current branch with the target branch. The difference is used to identify the PR's changes. This fits well with review workflows because the evaluated scope ties directly to the content proposed for merge.

Verify that:

- The target branch is configured correctly.
- CI has enough Git history to determine the merge base.
- The scanner analyzes the exact commit of the PR.
- Updating or rebasing the branch does not distort the comparison scope.
- Pipeline results are not mixed up with another concurrently running commit.

If CI performs a shallow clone and lacks necessary history, some tools may fail to identify changes accurately. In that case, new-code measures or PR decoration can be missing or inaccurate.

### 3.2. Version-based baseline

If the team releases by version, the previous version can be chosen as the milestone. This helps evaluate changes from the prior release to the current one.

Maintain consistent version conventions. If the version marker is changed or missing from history, the new-code scope can fluctuate unexpectedly. Teams also need to distinguish code changed after a release from code that landed on a branch but has not yet been released.

### 3.3. Date-based baseline

A date-based baseline establishes a starting point for the policy. Changes after that date are treated as new according to the tool's rules.

This can be helpful when a team begins applying a quality gate to a legacy repository. However, the reference date must be recorded and kept stable. Changing the date arbitrarily can make new-code numbers rise or fall even when the source code has not changed.

### 3.4. When is a baseline wrong?

Signs that the baseline needs inspection:

- A PR displays too much legacy code as new code.
- Newly added lines do not appear in new-code measures.
- Results swing sharply after a rebase or target-branch change.
- Different branches use inconsistent baselines.
- CI did not fetch enough history or the scanner analyzed the wrong commit.
- The version milestone or reference date was recently adjusted.

Before editing code to satisfy the gate, verify the baseline and the analyzed commit. If the baseline is wrong, any decision based on the new-code gate can be wrong as well.

## 4. Choosing Scope for Each Type of Measure

Not every measure carries the same meaning when applied to new code versus overall code. The team needs to look at how the platform calculates each measure and its corresponding input data.

### 4.1. Coverage

Coverage reflects the portion of code executed during test runs, according to the coverage type supported by the tool. When placing a gate on new code, the question is how well newly changed code has been exercised and measured by tests.

Benefits of new-code coverage:

- Encourages PRs to add tests for new or modified logic.
- Does not force a long-lived repository to immediately reach high overall coverage.
- Creates opportunities to raise test quality incrementally with each change.

Limitations to note:

- High coverage does not prove assertions check the right outcomes.
- Test reports must belong to the exact commit and run.
- Test files, generated code, or excluded files can affect the denominator.
- A small but high-risk change may need deeper testing even when coverage meets the threshold.
- How line, branch, or condition coverage is calculated depends on the tool.

Overall coverage is useful for tracking system-wide protection trends, though it can be dragged down by old modules with few tests. Do not require every small PR to raise overall coverage if the primary goal is simply not to degrade new code quality.

### 4.2. Duplication

Duplication measures repetition as defined by the scanner, usually based on tokens or structurally similar code blocks. A gate on new code helps avoid adding duplicated blocks while developing features.

New-code duplication is meaningful when the team wants PRs not to add further repetition. However:

- Similar code blocks should not always be merged.
- Generated code or boilerplate can inflate numbers.
- Two structurally different snippets can still duplicate business logic.
- Results depend on line/token thresholds, file types, and exclusion scopes.

Overall duplication helps identify large pockets of repetition across the repository and plan refactoring. It is usually a long-term improvement metric rather than a condition forcing every PR to fix all legacy debt.

### 4.3. Issues: bugs, vulnerabilities, and code smells

Findings can be categorized into bugs, vulnerabilities, security hotspots, or code smells depending on the platform.

A gate on new code helps prevent PRs from introducing issues in controlled categories. For example, a team can require zero new blockers or zero new vulnerabilities above a threshold.

Watch out for these cases:

- An old issue fixed or reopened may be classified by the platform under its own rules.
- An issue on an old line affected by a new change may still need review.
- Enabling a new rule can produce additional findings without any source code change.
- Issue severity and status do not automatically equate to actual risk level.

Overall issue count helps track existing backlog debt, but an overly strict overall gate can block the team on issues unrelated to the current PR. These can be managed via backlog, SLAs, or dedicated gates for critical components.

### 4.4. Complexity and maintainability

Complexity is typically measured per method, function, or control structure as defined by the tool. A gate can control the number of methods exceeding a threshold or a maintainability rating.

New-code conditions help limit adding overly complex logic in the area being changed. However, complexity metrics can be hard to compare across languages or tools. A function with many branches might express business rules clearly; a short function can still be hard to understand due to hidden dependencies.

Overall complexity and maintainability help locate refactoring targets, but an overall threshold should not become a reason to force a small PR to fix unrelated modules.

### 4.5. Security and dependencies

SAST can report findings on new code or the entire codebase depending on configuration. SCA typically needs to inspect the current dependency tree and artifacts, because an old dependency can have a newly disclosed advisory even when zero lines of code changed.

Therefore, distinguish the scope of the gate from the scope of scanning activities:

- A gate on new code can control new vulnerabilities introduced by the current change.
- Periodic full dependency scanning can detect new advisories in existing packages.
- Secret scanning may need to check the diff, the entire repository, or Git history depending on policy.
- Artifact scanning must evaluate the components actually packaged and released.

Do not rely solely on a new-code gate to conclude that legacy dependencies or secrets in history carry no risk.

## 5. When Should You Choose a New-Code Gate?

A new-code gate is typically suitable when:

- The repository is long-lived and has significant existing quality debt.
- The team wants to prevent new changes from making things worse.
- PRs are the primary unit of review and control.
- There are not yet resources to fix all historical issues.
- The team is rolling out quality standards in phases.

Benefits:

1. Focuses accountability on the changed portion that the PR author can control.
2. Reduces blocking PRs due to unrelated technical debt.
3. Creates a measurable improvement path change by change.
4. Integrates easily with PR reviews and tests.
5. Allows gradually raising thresholds as the team gains data and experience.

However, a new-code gate has limitations. It may not prevent a new change from continuing to depend on a risky legacy module; it does not automatically address vulnerabilities in old dependencies; and it does not guarantee untouched code is safe. Therefore, parallel mechanisms for managing overall risk are needed.

## 6. When Should You Choose an Overall-Code Gate?

An overall-code gate is appropriate when:

- The project is new, the baseline is clean, or quality debt is low.
- A component has strict overall quality requirements.
- The organization mandates that all modules meet thresholds.
- The team is executing a well-scoped quality improvement initiative.
- The gate is used at release milestones or scheduled checks rather than blocking every PR.

Benefits:

- Shows the overall state of the repository.
- Prevents old issues from disappearing from reports.
- Supports setting technical debt reduction targets.
- Fits pre-release readiness assessments.

Risks of using an overall gate on every PR:

- A small PR can fail due to unrelated historical issues.
- The team may have to touch many areas outside the scope of the change.
- If legacy debt is large, the gate can stay perpetually red and lose its warning signal.
- Teams are tempted to disable the gate or grant broad exceptions just to keep shipping.

If you want to use an overall gate, verify that the baseline is healthy enough or that a remediation plan is in place before turning on blocking mode.

## 7. Strategy for Combining Both Scopes

In many repositories, a practical approach is to use a new-code gate as a mandatory condition for PRs while tracking overall measures as quality management goals.

Example:

| Control layer | Scope | Usage |
|---|---|---|
| PR quality gate | New code | Mandatory condition before merge |
| Security/dependency review | New code and affected components | Check new risks introduced by the change |
| Scheduled full scan | Overall code and dependencies | Find legacy issues and new advisories |
| Overall quality dashboard | Overall code | Track trends, technical debt, and risky modules |
| Release readiness | Full artifacts or release scope | Confirm release conditions per policy |

This combination keeps a small PR from carrying all historical debt while keeping legacy issues visible and planned for remediation.

Separate overall conditions can be applied to critical components. For example, a payment processing service may have to maintain zero confirmed critical vulnerabilities across the entire artifact, while PR coverage and duplication are still evaluated on new code. Specific conditions must be based on risk and tool measurement capabilities.

## 8. Setting Thresholds and Transitioning from Overall to New Code

Do not change gate scope abruptly. A controlled transition can include:

### Step 1: Measure the current state

Run a full analysis on the main branch and record:

- Overall coverage, duplication, and relevant measures.
- Issue counts by type and severity.
- Modules with high technical debt or risk.
- Analyzed file scope and excluded areas.
- Current baseline and test data quality.

### Step 2: Define targets for new code

Select conditions the team can control in each PR. For example:

- No new blockers or new vulnerabilities in categories that must be blocked.
- Coverage on new code meets an enforceable threshold.
- Duplication on new code stays within limits.
- Exceptions must have an owner and expiration date.

Numbers should be based on real data, not mechanically copied from other projects.

### Step 3: Pilot and observe

Initially, gate results can be displayed without blocking merges, if the platform supports observation mode. Monitor:

- How many PRs fail and why.
- Whether there are false alarms or missing data.
- Whether the baseline stays stable across branches.
- Whether CI duration increases noticeably.
- Whether the team can resolve new findings within its current development cadence.

### Step 4: Enable the gate for PRs

Once results are trustworthy, enable the new-code gate conditions per policy. Publish thresholds, the new-code definition, and the exception workflow to relevant teams.

### Step 5: Plan for overall debt

Use the overall report to group legacy debt by risk, module, and fix cost. Prioritize areas that change frequently, have high business impact, or carry significant security findings.

### Step 6: Gradually raise targets

As the team improves tests and reduces new findings, coverage thresholds can be increased or duplication conditions tightened. Every change needs an effective date and, if possible, a before/after comparison on the same baseline.

## 9. Example of Calculating and Interpreting Conditions

Suppose a PR modifies a billing module. The team sets a gate on new code:

| Condition | Threshold |
|---|---:|
| New blocker issues | 0 |
| New critical vulnerabilities | 0 |
| New-code coverage | >= 80% |
| New-code duplication | <= 3% |

PR analysis results:

| Measure | Result | Evaluation |
|---|---:|---|
| New blocker issues | 0 | Passed |
| New critical vulnerabilities | 0 | Passed |
| New-code coverage | 84% | Passed |
| New-code duplication | 2.1% | Passed |

The gate on new code passes. Yet suppose the repository's overall coverage is only 54% because many old modules lack tests. This result is not a contradiction: the current PR meets the conditions for its changes, while the overall system still has testing debt.

The team must continue monitoring overall coverage and plan to add tests for old modules. Do not use a passed new-code gate status to declare that the entire repository has met coverage goals.

In the next PR, if new-code coverage is 72%, the gate will fail even though overall coverage may still remain at 54%. In that case, the author needs to add tests for the changed code or verify whether the test report matches the right commit and scope.

## 10. Risks of Mis-defining Scope

### 10.1. Baseline mismatch with branch

If the target branch is wrong or the merge base is inaccurate, the tool may count too many or too few lines as new. The gate result then does not accurately represent the PR.

### 10.2. Coverage data does not belong to the current commit

A test report from an earlier build can skew coverage up or down. Reports must be tied to the exact commit, build, and run.

### 10.3. Changing exclusion configuration

If the team adds a directory to exclusions, overall and new-code measures can shift because the analyzed scope changed. Distinguish code-driven changes from configuration-driven changes.

### 10.4. Changing the new-code definition unrecorded

Changing the date, version, or reference branch can reclassify a large amount of code. This can flip gate status even without source code changes.

### 10.5. Looking only at gate status

Gate passed only reflects the configured conditions. Gate failed must be analyzed condition by condition. Do not ignore issues outside the gate or treat the gate as complete certification of quality.

### 10.6. Neglecting old findings

A new-code gate can keep PRs green while legacy debt never shrinks. Without owners, a plan, and overall goals, the repository can accumulate risk in rarely touched modules.

## 11. Handling Missing or Not-Applicable Measures

A gate condition may go unevaluated due to a missing test report, unsupported language, too small a code scope, or lack of a corresponding measure on the platform.

The team should clearly define statuses:

- **Measured and passed:** condition is evaluated and meets the threshold.
- **Measured and failed:** condition is evaluated and violates the threshold.
- **No data:** insufficient data to evaluate.
- **Not applicable:** measure is meaningless or unsupported for that scope.

Do not treat missing data as 0 or passed by default. For example, having no coverage report does not mean coverage is 100%. CI policy needs to specify when missing data blocks merges, requires rerunning the pipeline, or is handled as a time-bound exception.

For small or highly volatile measures, teams should also avoid overly rigid thresholds without examining the calculation and stability. A PR adding only a few lines can show huge coverage swings when one branch is untested.

## 12. Gate Scope Selection Checklist

### Before choosing a scope

- [ ] Goal defined: prevent new issues or control overall state?
- [ ] Amount of existing quality debt in the repository is known?
- [ ] Platform's definition of new code is confirmed.
- [ ] Baseline chosen matches branching and release workflow.
- [ ] File scope, exclusions, and build/test data verified.

### When using a new-code gate

- [ ] Conditions relate directly to the changed portion.
- [ ] PR is linked to the right target branch and commit.
- [ ] New findings and old issues are classified properly.
- [ ] Mechanism exists to track overall technical debt.
- [ ] Legacy dependencies, secrets, and artifacts are still checked under separate policies.

### When using an overall-code gate

- [ ] Overall baseline is healthy enough or a remediation plan exists.
- [ ] Team has owners for historical findings.
- [ ] Gate conditions match the risk level of the entire component.
- [ ] Way exists to avoid blocking PRs on unrelated issues when policy allows.
- [ ] Thresholds and exceptions are reviewed periodically.

### During operation

- [ ] Gate is evaluated on the right analysis and commit.
- [ ] Missing data is shown as not evaluated, not automatically passed.
- [ ] Any baseline or threshold changes are recorded.
- [ ] Overall measures are tracked alongside new-code measures.
- [ ] Legacy findings have an appropriate plan, assignee, and timeline.

## 13. Principles for Long-Term Maintenance

Gate scope can evolve as a repository matures. A new project might start with overall conditions because the baseline is still clean. As the system grows and accumulates technical debt, the team can shift to a new-code gate to maintain standards for changes. Once legacy debt is addressed and overall measures stabilize, the team can bring back certain overall conditions.

Every transition should be treated as a policy change: define the goal, baseline, threshold, owner, effective time, and how impact will be tracked. Configuration versions or change history should be saved to explain why gates at two different times differ.

A sustainable strategy usually combines both perspectives: using new code to control the quality of each PR and using overall code to manage the long-term health of the repository. This combination lets the team improve continuously while maintaining accountability for existing risks.

## 14. Conclusion

Choosing conditions on new code or overall code is a decision about the scope and control objective of the quality gate. New code is well-suited for preventing quality debt from increasing in each change; overall code is suited for tracking and managing the general state of the repository. An accurate baseline is essential for a new-code gate to produce reliable results.

Teams should base measures and thresholds on data, verify report completeness, maintain a backlog for legacy issues, and record every policy change. When combining a new-code gate with overall-code monitoring, continuous inspection provides actionable feedback on commits and PRs while supporting software quality improvement over time.
