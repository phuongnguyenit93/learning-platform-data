# Modifying Legacy Code Can Bring Those Edits into the New Code Scope

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, teams integrate code quality evaluation into commits, pull requests (PRs), and CI using rules, quality profiles, quality gates, and metrics like coverage, duplication, and complexity. A common scenario occurs when a developer fixes a long-standing bug in the codebase. Even though that logic was written earlier, the newly edited lines may be treated by the system as **New Code** in the new analysis run.

This does not mean the entire old file automatically becomes new code. Scope is determined by how the platform detects changes and the configured baseline. Many tools rely on version control (SCM) metadata, diffs, or a reference point to identify added or modified lines. Some tools may use a release version or a time period to define New Code. Therefore, understand your tool's policy before interpreting results.

This lesson explains the relationship between modifying legacy code and New Code, how scope changes affect issues and metrics, how to keep baselines trustworthy, and how to handle PRs that fix technical debt while keeping quality under control.

## 1. New Code and Legacy Code Are Two Related Scopes

### 1.1. What Is Legacy Code?

Legacy Code is code that already existed in the codebase before the current change. Old code may be running stably, have thorough tests, or carry technical debt such as:

- Pre-existing issues from many prior analyses.
- Functions with high complexity.
- Duplicated code blocks.
- Low coverage or missing tests for certain branches.
- Hard-to-read structure, tight coupling, or difficulty changing.
- Older conventions that differ from current standards.

"Legacy code" does not mean low-quality code. A module written long ago with clear design and solid tests can still be reliable code. Likewise, new code is not inherently good just because it was recently written.

### 1.2. What Is New Code?

New Code is code identified by the tool or team as new relative to a reference point (baseline). Depending on the platform and configuration, this scope may be based on:

- Lines added or modified compared to a reference branch.
- Changes within a PR or branch.
- A selected commit or release version used as a reference.
- Code created within a configured time period.
- The platform's specific new-code rules.

New Code does not necessarily mean only newly added lines. When a developer modifies an old line, the updated line may be included in the New Code scope if the tool detects it as a change. This is why a PR fixing legacy code can still be subject to quality gate conditions for New Code.

### 1.3. Relationship Between the Two Scopes

You can picture it as:

- **Legacy Code:** code existing before the baseline.
- **Changed Code:** code affected by the current change.
- **New Code:** code defined by policy or tooling as new relative to the baseline.
- **Overall Code:** the entire analyzed codebase scope.

Changed Code and New Code often overlap but are not always identical. For example, one tool may count modified lines as New Code, while another focuses on added lines. A time-based baseline can also make recently created code count as New Code even if the current PR did not edit those lines.

~~~mermaid
flowchart TD
    A["Codebase before change"] --> B["Legacy Code"]
    B --> C["Developer edits part of legacy code"]
    C --> D["SCM / baseline identifies changed part"]
    D --> E["New Code per tool configuration"]
    B --> F["Unchanged legacy code"]
    E --> G["Evaluate issues and metrics of change"]
    F --> H["Track overall issues and metrics"]
    G --> I["Quality Gate / PR"]
    H --> J["Dashboard and tech debt backlog"]
~~~

The key takeaway is that the evaluated scope depends on the New Code definition and how the tool detects changes. Do not assume every line in a modified file becomes New Code.

## 2. Why Can Editing a Legacy Line Change New Code Results?

When a developer modifies code, the version control system records a diff between the current revision and the reference revision. The analysis tool can use that diff along with SCM metadata to identify new or changed lines.

For example, a years-old fee-calculation function has an incorrect rounding expression on one line. A developer fixes the expression on that line and adds a boundary-value check. The modified line and newly added lines may be placed into New Code. Other unmodified parts of the function usually remain in existing code scope, depending on the tool's rules.

This matters for the quality gate:

- Rules can evaluate new or modified lines.
- New Code coverage may require tests for the newly fixed logic.
- Complexity or duplication may be recalculated within whatever scope the tool supports.
- An old issue that gets fixed may transition to Resolved after the new analysis.
- A new issue introduced in the edited section can cause the gate to fail.

Modifying legacy code therefore creates quality accountability for the current change. Teams should not assume a PR fixing an old bug is exempt from checks simply because the feature has existed for a long time.

### 2.1. Not Every Line in the File Automatically Becomes New Code

Suppose **refund-service.ts** has 500 lines and a PR changes only 8 lines. If the tool uses SCM diffs to define New Code, the new scope usually focuses on the added or modified lines and related parts per tool rules.

Certain operations can make the change scope larger than expected:

- A formatter rewrites the entire file.
- Changing line endings or file encoding causes the diff to mark many lines as changed.
- Broad refactoring alters the structure of many lines.
- Moving or renaming a file prevents the tool from matching it to the old file.
- Checking out without full SCM history prevents the tool from determining the baseline or blame.

If a small change makes nearly the whole file appear in the diff, check diff generation, formatter config, and SCM history before interpreting metrics.

### 2.2. Deleted Lines Mean Something Different from Added or Modified Lines

Deleting old code can make issues or duplication disappear from results, but deleted lines are not new lines of code needing coverage measurement. Some metrics may shift because the denominator and code volume shrank.

For instance, a developer deletes an unused error-handling branch. Complexity may decrease due to fewer branches. Coverage may shift because the number of executable lines decreased. Read the updated metrics alongside the diff to see whether changes came from deleting code or adding tests.

## 3. The Baseline Decides What Counts as New Code

A baseline is the reference point used to compare and determine the New Code scope. Inconsistent baseline configuration can cause the exact same change to produce different results.

### 3.1. Common Baseline Methods

| Method | Meaning | Notes |
|---|---|---|
| Compare against target branch | Determines PR changes relative to the target branch | Must pass accurate source/target branches and have sufficient SCM history |
| Compare against release version | Considers code changed since a release | Must update the release baseline per convention |
| Compare against specific commit | Uses a fixed revision as the reference point | Must manage the reference commit and update intentionally |
| Time period | Considers code created or changed within a configured timeframe | Results can change over time even if the PR does not change |
| Platform automatic mechanism | Platform determines the reference automatically per project setup | Must understand rules and verify when changing main branch or history |

No single method suits every project. Teams must pick one matching their release model, Git workflow, and quality gate goals.

### 3.2. Wrong Baselines Distort Scope

Common situations include:

- The analysis system treats **master** as the main branch while the repository has moved to **main**.
- The PR compares against the wrong target branch.
- The pipeline uses a shallow clone and lacks the merge base.
- Branch analysis does not receive needed SCM information.
- The release baseline was not updated after a release.
- New Code configuration changed between analyses without documentation.

When the baseline is wrong, new issues may be flagged as old issues or vice versa. New Code coverage and related metrics may also fluctuate unexpectedly.

### 3.3. Keep the Baseline Stable and Traceable

When changing the baseline, record:

- Old reference and new reference.
- Reason for the change.
- Affected projects and branches.
- Effective timestamp.
- Approver.
- How the change affects historical issues and metrics.

Do not change the baseline just to make a gate pass. If a change is needed because the project released a new version or switched its main branch, document it clearly so readers understand shifts in reports.

## 4. How Are Old Issues Handled When Modifying Code?

When a PR modifies code containing existing issues, analysis results can change in several ways.

### 4.1. Issue Is Resolved

If the change removes the root cause of the issue, the new analysis can detect that the issue is resolved. The tool may transition the issue to Resolved or an equivalent status.

Example: an old function caught an exception and ignored it. A PR adds error logging and returns an appropriate status. The scanner analyzes the new commit and no longer triggers the rule. The old issue is marked resolved per the platform's lifecycle.

### 4.2. Old Issue Still Persists

If a PR only modifies a different part of the function without fixing the line causing the issue, the old warning may remain. Editing a file does not mean every issue in that file has been addressed.

Do not close an issue merely because the file appeared in a PR. Verify the exact location, rule, and evidence on the new revision.

### 4.3. Old Issue Is Moved

Refactoring can move logic to another function or file. The tool may recognize the matching issue at the new location, or treat it as a new finding if it cannot track fingerprints or SCM history.

When moving code:

- Check whether the old issue and new finding share the same root cause.
- Confirm whether the tool detects renames/moves.
- Keep links to the original ticket or issue.
- Run analysis on the new revision.
- Do not close the old issue until confirming the problem is fixed or intentionally relocated.

### 4.4. New Issue Appears in the Fix

A PR fixing an old issue can accidentally introduce a new problem—for example, adding a complex condition, missing an error case, or introducing duplication. Because modified lines can fall under New Code, the quality gate can catch this right in the PR.

That is useful feedback: fixing technical debt still needs to meet current quality standards.

## 5. Metrics Can Change When Modifying Legacy Code

Beyond issues, metrics can also change when developers edit existing code. Distinguish New Code metrics from overall codebase metrics.

### 5.1. Coverage

If an old logic line is modified, the tool may treat the updated line as New Code. New Code coverage then reflects whether tests executed this modified section.

For example, a developer modifies a refund-amount condition but only runs tests for the normal case. Tests may miss the zero-amount or partially refunded branch. New Code coverage may drop or miss the threshold even while overall project coverage remains high.

How to handle:

1. Pinpoint the exact changed lines and related branches.
2. Add tests for behavior before and after the fix.
3. Verify assertions validate business outcomes.
4. Generate coverage reports from the exact commit.
5. Confirm the scanner imports the report and calculates New Code coverage against the current baseline.

Coverage does not prove tests are thorough, so still inspect edge cases and dependency failures.

### 5.2. Duplication

When editing legacy code, a developer might copy logic from elsewhere or repeat common handling across multiple branches. New Code duplication can rise even when the overall codebase changes very little.

Conversely, if the PR consolidates duplicates sharing the same meaning into a shared function, overall duplication can decrease. Verify whether the abstraction fits responsibilities and change lifecycles.

Do not merge code blocks just because they look syntactically similar. If two blocks carry different business meanings and will evolve independently, abstracting them can create unnecessary coupling.

### 5.3. Complexity

Editing an old function can raise or lower complexity:

- Adding multiple exception-handling branches can increase complexity.
- Extracting clear responsibilities can reduce the main function's complexity.
- Removing obsolete branches can lower complexity.
- Moving logic to another function can redistribute complexity across functions.

Check which complexity metric the tool measures, such as cyclomatic or cognitive complexity. Do not look only at file totals while overlooking newly created functions and call flows between components.

### 5.4. Issue Count and Overall Quality

A PR fixing multiple old issues can reduce total issues while increasing New Code lines. Another PR might edit one line yet introduce a new issue. Therefore, inspect simultaneously:

- New issues on New Code.
- Resolved or closed issues.
- Remaining issues on overall code.
- Coverage, duplication, and complexity.
- Change scope and business impact.

Do not treat a dropping issue count as sole proof of improved quality. Verify tests, behavior, and related metrics.

## 6. Example: Fixing a Long-Standing Refund Calculation Function

Suppose **refund-service.ts** has a function calculating refundable amounts from years ago. An old issue points out that the function mishandles previously refunded amounts.

The current PR updates the condition and adds tests.

### Before the Fix

~~~typescript
function refundableAmount(paid: number, refunded: number): number {
  if (refunded > paid) {
    return 0;
  }
  return paid - refunded;
}
~~~

Suppose the old logic failed to handle negative values or invalid inputs. A rule or current test flags this risk.

### After the Fix

~~~typescript
function refundableAmount(paid: number, refunded: number): number {
  if (!Number.isFinite(paid) || !Number.isFinite(refunded)) {
    throw new Error("Invalid refund amount");
  }

  if (paid < 0 || refunded < 0 || refunded > paid) {
    return 0;
  }

  return paid - refunded;
}
~~~

This is a simple illustrative example; real handling depends on currency rules, data types, and the system's business contract.

### How the System Might Evaluate It

| Component | Before PR | After PR |
|---|---|---|
| Legacy issue | Issue about invalid data is open | Can become Resolved if analysis confirms it is fixed |
| New Code | No change scope yet | Added/modified lines may fall into New Code |
| Coverage | Old tests covered only normal cases | Needs tests for invalid data and boundary values |
| Complexity | Simple function but missing checks | May increase due to added branches; evaluate structure |
| Quality gate | Not applicable without PR | Evaluates New Code conditions against baseline |

A test suite might verify:

~~~typescript
describe("refundableAmount", () => {
  it("returns the remaining refundable amount", () => {
    expect(refundableAmount(100, 30)).toBe(70);
  });

  it("returns zero when the previous refund exceeds payment", () => {
    expect(refundableAmount(100, 120)).toBe(0);
  });

  it("rejects non-finite values", () => {
    expect(() => refundableAmount(Number.NaN, 0)).toThrow();
  });
});
~~~

After CI runs, the team should verify:

- The scanner analyzed the PR's exact commit.
- The baseline compared against the correct target branch.
- The old issue transitioned status based on the new analysis result.
- The coverage report belongs to the exact revision.
- New Code coverage meets policy conditions.
- Complexity and duplication introduce no new problems.
- Tests verify expected behavior accurately.

If the quality gate fails due to low New Code coverage, it may signal that the edited part lacks enough tests. Do not change the baseline or exclude the function just to let the PR pass.

## 7. How to Modify Legacy Code While Controlling Change Scope

When touching legacy code, teams often want to clean up neighboring issues. However, expanding scope too much can make the PR hard to review and increase regression risk.

A controlled approach:

1. Identify the issue or behavior needing a fix.
2. Read existing tests and add a test reproducing the issue.
3. Make the minimal change needed to fix the root cause.
4. Check other warnings lying directly within the modified code.
5. Refactor further only if it makes the fix safer or clarifies responsibilities.
6. Create separate tickets for out-of-scope technical debt.
7. Re-run tests and analysis on the new revision.

This approach does not forbid improving legacy code. It helps teams prioritize directly related changes, keep diffs understandable, and maintain evidence for every action.

### 7.1. Applying the Boy Scout Principle on Touched Code

When modifying legacy code, you can address additional small issues if they:

- Lie within the same change area.
- Can be fixed safely.
- Have tests protecting behavior.
- Do not bloat the PR or alter responsibilities outside the goal.
- Can be verified by analysis and review.

If an old issue lies elsewhere or needs major refactoring, log it and schedule it separately. Never expand a PR to the point where it is hard to tell which change caused a test or metric outcome.

### 7.2. Reducing Diff Noise

Whole-file formatting changes or moving unrelated lines can cause tools to detect excessive New Code. Do the following:

- Run the formatter with a consistent config before starting, or separate formatting commits when appropriate.
- Avoid unintended line-ending or encoding changes.
- Separate broad refactoring from business bug fixes when it clarifies review.
- Inspect diffs and added/modified/deleted line stats.
- Verify SCM detects renames/moves properly.

If the analysis tool uses blame or diffs to detect New Code, complete SCM history helps keep scope accurate.

## 8. When Does Modifying Legacy Code Unexpectedly Alter New Code?

### 8.1. Reformatting an Entire File

A formatting pass can create a massive diff even though logic did not change. If the system treats all changed lines as New Code, coverage or issues on that scope can swing sharply.

Handle this by separating formatting commits from logic commits when appropriate, keeping formatter configs consistent, and inspecting diffs before submitting a PR.

### 8.2. Renaming or Moving Files

Some version control tools detect renames and preserve blame history. Some analysis tools may not track that relationship in every case. Moved code may then be treated as new.

Check SCM metadata, scanner config, and how the platform handles file moves. Never assume old issues will automatically keep their identifiers after moving files.

### 8.3. Missing Git History

Shallow clones or checkouts missing reference commits can prevent tools from determining diffs, blame, or merge bases accurately. As a result, many old lines may be marked new or New Code may fail to compute.

If the New Code scope looks abnormal, inspect fetch depth, target branch, merge base, and revision metadata before tweaking rules or gates.

### 8.4. Changing the Baseline or Main Branch

Switching the main branch, release baseline, or New Code definition can cause many old issues to be re-evaluated in the new scope. This is a configuration change, not necessarily a change in code quality.

Record the old reference, new reference, and effective date to distinguish config-driven fluctuations from code-driven ones.

## 9. How Should Quality Gates Control New Code and Manage Legacy Debt?

A common policy is requiring New Code to meet quality criteria while monitoring overall code to plan improvements.

For example, a PR gate might require:

- No new issues above a specified severity.
- New Code coverage meeting an agreed threshold.
- New Code duplication within limits.
- No unresolved new vulnerabilities.
- Valid analysis and coverage data.

Meanwhile, the overall code dashboard tracks:

- Total open legacy issues.
- Overall project coverage.
- Duplication and complexity trends.
- Issue aging and high-tech-debt areas.
- Module-by-module debt reduction plans.

### 9.1. Do Not Use a New Code Gate to Forget Legacy Code

Gates focusing on new changes avoid forcing every PR to solve all technical debt. However, without a backlog and roadmap for legacy issues, overall quality may stagnate.

Two parallel workstreams can be maintained:

- **PR quality:** controls issues introduced or exposed by current changes.
- **Legacy improvement:** addresses old issues by risk, change frequency, impact, and maintenance cost.

When a PR fixes an old issue, its modified lines may go through the New Code gate. This creates an incentive to fix technical debt to current standards while continuing to track untouched legacy issues.

### 9.2. Do Not Relax the Gate to Excuse a Fix

If a PR modifying legacy code fails the New Code gate, inspect the specific condition:

- Is coverage low because modified lines lack tests?
- Did complexity rise from adding too many branches?
- Did duplication rise from copying logic?
- Did a new issue appear in the modified code?
- Is coverage data missing or is the baseline wrong?

Fix the root cause and re-run analysis. Only adjust the gate when the policy itself is no longer suitable and with a documented decision—never to hide an individual failing run.

## 10. Practical Workflow for a PR Modifying Legacy Code

Before starting:

1. Identify the old issue, faulty behavior, or metric to improve.
2. Record the project, branch, commit, and current analysis.
3. Check the baseline and New Code scope.
4. Identify tests needed to protect behavior.

During implementation:

1. Write a test reproducing the issue if appropriate.
2. Fix the root cause.
3. Keep the diff focused and avoid unrelated formatting edits.
4. Review other issues directly within the modified code.
5. Document the decision if a related warning is deferred.

After implementation:

1. Run tests on the new revision.
2. Generate coverage reports from the exact revision.
3. Run the scanner with the right project and PR metadata.
4. Confirm analysis completed and New Code was computed accurately.
5. Inspect old issues, new issues, coverage, duplication, and complexity.
6. Read quality gate conditions and resolve failure causes.
7. Update the ticket with the PR link and new evidence.

## 11. Checklist When Modifying Legacy Code

Before merging a PR that modifies legacy code, verify:

- [ ] The old issue or behavior needing a fix is clearly identified.
- [ ] Correct project, branch, target branch, and commit SHA are confirmed.
- [ ] Platform definitions for New Code and baseline are understood.
- [ ] Diff reflects actual changed code, free of formatting or line-ending noise.
- [ ] Old issues are re-verified on the new revision.
- [ ] Unresolved issues remain tracked with rationale if deferred.
- [ ] Added or modified lines have appropriate tests.
- [ ] Coverage reports belong to the right commit and scope.
- [ ] Duplication and complexity are interpreted in the context of the change.
- [ ] No severe new issues were introduced by the fix.
- [ ] Renames/moves and SCM history are properly detected if applicable.
- [ ] Quality gate is evaluated on valid data.
- [ ] Out-of-scope technical debt is logged as separate work items.

## Conclusion

Modifying legacy code can bring added or edited lines into the New Code scope, depending on how the tool determines baselines and SCM changes. This ensures technical debt fixes meet the same control standards as new code: issues are re-evaluated, coverage requires proper tests, and metrics can shift with the diff. Teams must understand their baseline, preserve complete SCM history, avoid noisy diffs, verify issue states on the new revision, and manage untouched technical debt via a separate backlog. By clearly separating New Code from overall code, teams can improve legacy code step by step while keeping quality gates meaningful and analysis results traceable.
