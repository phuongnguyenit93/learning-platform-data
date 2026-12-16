# Distinguishing New, Pre-existing, and Reintroduced Issues

When analyzing a repository that has evolved over months or years, quality reports often mix newly introduced problems with pre-existing ones. A pull request (PR) can add a new issue, touch a file that already has many alerts, or inadvertently bring back an issue that was previously fixed. If a team only looks at the project's total issue count, it is very hard to tell whether the current change improved or degraded quality.

For continuous code quality management, teams must distinguish new issues, pre-existing (legacy) issues, and reintroduced (or reopened) issues. This is a classification based on history and a finding's relationship across analysis runs, distinct from classification by nature such as bug, code smell, and vulnerability. A bug can be new or pre-existing; a vulnerability can reoccur after a fix is reverted. These two dimensions complement each other and help teams understand both the type of risk and when it originated.

## Three Historical States of a Finding

### New issue: introduced in the change under review

A new issue is a finding identified by the tool as belonging to new or modified code relative to a chosen baseline. In a PR workflow, teams typically focus on issues introduced or exposed by the current commit within new code. The goal is to prevent quality from degrading further as the project grows.

For example, a PR adds `calculateDiscount()` and the tool detects an unsafe null-handling branch in the method. If this issue falls within the tool's new-code scope, it is treated as a new issue. The team can require fixing it before merge under quality gate policy.

The definition of "new" depends on the reference point and comparison method. Tools may use the target branch, main branch, baseline creation date, reference commit, or SCM data to determine new code. An issue detected for the first time today is not necessarily a new issue: it may sit in legacy code that was previously skipped because a rule was off or analysis scope did not cover it.

### Pre-existing issue: present in code before the current change

A pre-existing issue is an issue that existed in legacy code before the PR or commit under review was created. These are often called legacy issues or technical debt findings. They may still pose risk, though not necessarily created by the current change.

For example, a billing module has had multiple complexity warnings for a while. A PR only edits invoice display text without touching the flagged functions. Those complexity issues remain pre-existing issues of the module, even though the post-PR analysis report still lists them.

"Pre-existing" does not mean harmless or exempt from fixing. Teams need to record, classify, prioritize by risk, and schedule remediation. For severe security issues, teams may need to fix them immediately even if they have existed for a long time. For low-impact code smells in stable areas, they can go into the backlog and be handled alongside relevant future changes.

### Reintroduced issue: previously resolved problem that returns

A reintroduced issue is an issue previously confirmed resolved or closed, but later detected again. Causes can include a commit reverting the fix, another change stripping away a safeguard, or the same defect pattern being copied to a new location.

For example, a team added an access-control check to `GET /orders/{id}` and closed the alert. Several sprints later, a refactor replaces the check function with older logic and drops the order-ownership verification. If the issue reappears in the same logical spot, it may be a reopened or reintroduced alert. If another endpoint copies the unguarded logic, it may be a new issue with the same root cause rather than necessarily the exact same issue.

Reintroduced issues must be linked to prior resolution history so the team can find why the fix did not hold. Beyond fixing the current location, consider regression tests, review checklists, shared helpers, or rules that prevent the defect pattern from returning.

## Quick Comparison Table

| Historical group | Relation to current change | Key question | Management direction |
|---|---|---|---|
| New issue | Arises in new or modified code per baseline | Did this PR add new issues? | Check via PR and quality gate; fix before merge per policy |
| Pre-existing issue | Existed prior to the current change | What quality debt currently remains in the system? | Store in backlog, assess risk, and plan remediation |
| Reintroduced issue | Previously resolved issue detected again | Why did the prior fix lose effect? | Link history, find the reintroducing commit, and add safeguards |

An issue can also transition between groups over time. Once detected, a new issue becomes an existing issue in subsequent analysis runs. Once fixed and verified, it moves to resolved. If it returns after closure, it becomes a reopened or reintroduced issue per the tool's workflow.

## Two Classification Dimensions: Nature and History

Do not confuse historical groups with finding types. "Bug", "code smell", and "vulnerability" describe the nature of the issue. "New", "pre-existing", and "reintroduced" describe its relationship to code history and analysis runs.

| Finding nature | Can be new? | Can be pre-existing? | Can be reintroduced? |
|---|---:|---:|---:|
| Bug | Yes | Yes | Yes |
| Code smell | Yes | Yes | Yes |
| Vulnerability | Yes | Yes | Yes |
| Security hotspot needing review | Yes | Yes | May be re-detected or reopened when context changes |

For example, a SQL injection can be a new vulnerability in a PR; an overly long function can be a pre-existing code smell from years ago; a fixed permission-check flaw that gets reverted can be a reintroduced vulnerability. Identifying both dimensions helps teams pick the right owner and timeline.

## Baselines Govern How New Issues Are Identified

A baseline is the reference point a tool uses to separate legacy code from new code. This anchor can be based on the main branch, the PR target branch, a specific commit, or a point in time. Setup depends on the tool and repository workflow.

### Branch or reference-commit baseline

When analyzing a PR, the system can compare the working branch against the target branch. New or modified lines in the diff form the basis for identifying new issues. This suits PR feedback well, provided the target branch is kept up to date and analysis has sufficient SCM history.

If the target branch advances while a PR is open, diff scope and analysis results can shift. Therefore, tie reports to exact commits and re-run when the PR is updated or rebased.

### Date or period baseline

Some tools allow choosing a date as the cutoff separating new code from legacy code. Changes after that anchor may count as new code per tool rules. This is easy to adopt when bringing a long-lived project under control, though date anchors do not always align cleanly with individual PRs.

If the baseline date is changed arbitrarily, old issues can flip into new issues or vice versa. Teams must log when, why, and by whom a baseline was changed.

### Specific commit baseline

A stable commit can serve as the anchor for tracking new-code quality from that point onward. This enables reproducible results and ties data to Git history. However, if commits are rewritten, branches are force-pushed, or history is shallow, new-code detection can become inaccurate.

### Baselines must be governed as quality configuration

The baseline directly affects new issue counts, quality gate outcomes, and dashboard trends. Therefore, baseline changes require justification and configuration change logs. Never move a baseline just to lower new issue counts or make a gate pass.

When a baseline changes, teams should review:

- Is the new reference anchor a branch, commit, or timestamp?
- Which issues shifted from legacy to new or from new to legacy?
- Did file and module scope change?
- Are before and after reports still directly comparable?
- Do open PRs need re-analysis?

## Identifying New Issues via PRs and CI

In a continuous process, PR analysis is a key checkpoint because it evaluates changes before merge. A typical flow includes:

1. Developer creates commits and opens a PR.
2. CI checks out the exact commit and fetches target-branch or baseline info.
3. Build produces bytecode, classpath, and required reports.
4. Analyzer scans code within configured scope and identifies issues.
5. Tool compares issues against the baseline to distinguish new vs. pre-existing issues.
6. Quality gate checks conditions on new code, e.g., zero new blockers or coverage threshold met.
7. Developer resolves new issues, pushes follow-up commits, and CI re-analyzes.
8. After merge, the main branch continues to be scanned to update overall quality state.

```mermaid
flowchart TD
    A[Commit and open PR] --> B[Checkout commit with baseline]
    B --> C[Build and collect evidence]
    C --> D[Analyze code]
    D --> E[Compare issues against baseline]
    E --> F[Group: new and pre-existing]
    F --> G[Quality gate on new code]
    G --> H{Gate passes?}
    H -->|No| I[Fix new issues and update PR]
    I --> B
    H -->|Yes| J[Review and merge per policy]
    J --> K[Analyze integration branch]
    K --> L[Track pre-existing and reintroduced issues]
```

Not all tools detect new issues the same way. Some compare locations and fingerprints; others rely on SCM blame or a new-code definition. Readers must understand how their tool defines new code before using metrics to judge a PR.

## Pre-existing Issues Must Be Managed Deliberately

A mature project can hold more issues than a team can fix in one sprint. If every legacy issue gated every PR, teams would stay blocked by quality debt unrelated to the current change. If legacy issues are ignored completely, severe risks can linger indefinitely.

The solution is managing pre-existing issues in a prioritized backlog while ensuring new changes do not worsen the baseline. Teams can prioritize the backlog by:

- **Impact:** effect on functionality, data, security, or operations.
- **Exposure:** externally reachable call paths, required privileges, and trust boundaries.
- **Scope:** number of affected modules, services, users, or business flows.
- **Change frequency:** high-churn areas are good opportunities to clean up smells and duplication.
- **Remediation cost:** difficulty, regression risk, and coordination dependencies.
- **Detectability:** whether tests, logs, or data exist to verify the issue.

A severe pre-existing issue may still require immediate fixing. A "block new code only" rule is a debt-management tactic, not an exemption for security risks or user-impacting defects.

### Baselines and the clean-as-you-code principle

Teams can snapshot existing code as a baseline and apply quality gates to new code. For example, if a repository already has 300 code smell issues, the team can aim to introduce zero high-severity new code smells in PRs while reserving capacity each sprint to pay down high-priority legacy issues.

When a legacy issue is fixed inside a PR, it can be credited as reducing pre-existing debt. Make sure reports distinguish fixing legacy issues from introducing zero new issues. Both outcomes are valuable, yet represent different kinds of improvement.

## Identifying Reintroduced Issues vs. Similar Issues

Not every alert with the same description is the same issue. To determine reintroduction, teams must cross-check multiple signals.

### Fingerprints and issue identity

A fingerprint is an identifier generated by a tool from the rule, logical location, code snippet, or related context. It helps track an issue across runs even as line numbers shift. However, fingerprints are not absolute identifiers: major refactors, rule changes, or analyzer upgrades can alter fingerprints.

When an alert returns, inspect ID/fingerprint, rule, message, logical location, and status history. Do not rely solely on matching file name or line number.

### Same issue returning at the same spot

If an issue confirmed as fixed later reappears with the same faulty logic in the old spot, the team can reopen it or log a reintroduction per workflow. Track down the commit that reverted or broke the fix.

### Same defect pattern in another location

If another module exhibits the same type of bug or vulnerability, it is usually a new issue sharing the same root cause or pattern. Link them as related issues to devise shared prevention, but do not merge the histories of two separate locations into one issue if the tool tracks them independently.

### Alerts appearing due to rule or scope changes

Enabling a new rule, changing a profile, or bringing an excluded directory back into scope can cause old issues to appear in reports for the first time. These are not necessarily newly introduced or reintroduced defects. Check configuration history and when the code was authored to classify accurately.

## Investigation Workflow for Reintroduced Issues

When a closed issue is detected again, follow this sequence:

1. **Confirm identity:** compare fingerprint, rule, logical location, and content to confirm whether it is the same issue or a similar one.
2. **Inspect status history:** check when it was detected, triaged, fixed, verified, and closed.
3. **Locate the prior fix:** identify the PR, commit, and tests used to verify it previously.
4. **Find the reintroducing change:** inspect which commit reverted or bypassed the safeguard, even if the flagged line itself was untouched.
5. **Assess root cause:** did the previous fix patch only one spot? Did tests guard behavior or only implementation details? Did review miss a call path?
6. **Restore and strengthen controls:** fix the code, add regression tests, update shared helpers or rules, and adjust review guidelines if needed.
7. **Verify on the new commit:** run analysis, tests, and review; link back to prior history for traceability.

For example, a team once fixed a missing permission check by adding a condition in a controller. After refactoring, a developer moved logic to a service without migrating the authorization check. Old tests covered only the controller and missed direct service calls. When the issue returned, the team needed to enforce the check at the proper control boundary and test every call path rather than merely putting the condition back in the controller.

## Issue Lifecycle States

Teams must clearly define lifecycle statuses so "fixed" is not confused with "verified." Actual status names depend on the tool.

| Business status | Meaning | Next action |
|---|---|---|
| New / Open | Newly recorded finding | Triage, classify, and assign owner |
| Confirmed | Verified that the finding reflects a real problem | Prioritize and create fix task |
| In progress | Under investigation or remediation | Link PR/commit and update progress |
| Resolved / Fixed | Fix has been recorded | Wait for analysis and tests to verify on new commit |
| Verified / Closed | Evidence confirms resolution | Monitor across future analysis runs |
| Reopened / Reintroduced | Closed issue detected again | Investigate cause and link prior history |
| False positive | Alert invalid in verified context | Save evidence and waiver rationale |
| Won't fix / Accepted risk | Real issue intentionally deferred or left unfixed | Record approver, scope, and review date |

Some tools automatically close issues when no longer detected, whereas others require manual confirmation. Teams need to understand platform transition rules and avoid equating scanner status with work-tracker ticket status.

## Tracking Trends Instead of Counting Total Issues

To tell whether the process improves quality, track new issues, resolved pre-existing issues, and reintroduced issues separately. Total issue counts can drop while fixing legacy bugs even as many new defects slip in. Conversely, total counts can rise when enabling new rules or expanding scope, even though code quality did not suddenly degrade.

Useful operational metrics include:

| Metric | Meaning | Interpretation notes |
|---|---|---|
| New issues per period | New findings in commits/PRs or time window | Keep baseline and scope stable |
| PR rate with new issues | PRs with at least one new issue divided by total analyzed PRs | Depends on PR size, change type, and enabled rules |
| Pre-existing issues | Legacy issues not yet confirmed resolved | Break down by type, severity, module, and age |
| Resolved pre-existing issues | Legacy issues fixed and verified in period | Count only after verification evidence |
| Reopen rate | Closed issues later confirmed to have returned | Distinguish same issue from similar issue elsewhere |
| Issue age | Time from first detection to now or closure | View alongside severity and status |
| Resolution time | Time from intake to verified fix | Separate wait, fix, and verification time to spot bottlenecks |

Do not use these metrics as individual leaderboards. New issue counts depend on change size and complexity; legacy counts depend on project history; reopen rates depend on tool matching and team status discipline. Use data to find areas needing support and improve workflows.

## Cumulative Example Across Multiple Analysis Runs

Suppose the main branch holds 120 pre-existing issues before a sprint starts. A new PR adds a search feature:

- CI detects 2 new bugs and 1 new code smell in changed code.
- The report still shows the 120 legacy issues in other modules.
- The developer fixes the 2 bugs and refactors the code smell; the next analysis run confirms all 3 issues are resolved.
- In a subsequent PR, a change drops an authorization check fixed in the previous sprint. The scanner re-detects the issue at the same logical location.

After two PRs, the legacy count is still 120 because the three new issues were resolved, yet one older issue was reintroduced. Track separately: three new issues resolved, one issue reopened, and any new issues added in the next PR. Looking only at total issue counts would obscure the most important event—that an authorization safeguard was lost.

The team must locate the reintroducing commit, add tests for the missed call path, and review review practices. Meanwhile, the quality gate continues protecting new code so future PRs do not introduce fresh issues.

## Common Management Mistakes

- **Treating every first-seen issue as new:** old issues may merely be surfacing due to rule or scope changes.
- **No defined baseline:** new-code metrics shift every run and cannot be explained.
- **Moving baselines to lower new issues:** destroys consistency and hides downward trends.
- **Ignoring all pre-existing issues:** a severe vulnerability can continue impacting users.
- **Blocking only new issues without a legacy debt plan:** historical quality never improves.
- **Conflating similar issues with the same issue:** loses per-location traceability and repair history.
- **Closing issues right after a commit:** no evidence yet that the fix was analyzed and tested successfully.
- **Not linking reopened issues to prior fixes:** teams fail to discover why defects return.
- **Comparing metrics across mismatched configs:** profile, scanner, or scope shifts explain changes instead of code quality.
- **Using issue counts to judge developers:** encourages avoiding hard changes or closing alerts without evidence.

## Recommended Operating Conventions

For consistent categorization, teams should agree on these conventions:

1. Every report must link to commit, branch, profile, scope, and baseline used.
2. New issues are identified by the tool's new-code definition; document the reference anchor in project docs.
3. Pre-existing issues live in a backlog with owners, types, severities, and remediation plans.
4. Critical issues are evaluated by actual risk even when pre-existing.
5. Fixed issues close only after re-analysis and appropriate tests/reviews supply evidence.
6. Reintroduced issues must be checked against history, linked to prior fixes, and traced to the causing commit.
7. Similar issues in different spots are linked as shared-cause items while retaining distinct identities if they are separate findings.
8. Changes to baselines, rules, or scope require rationale, an owner, and metric-impact notes.
9. Dashboards separate new, pre-existing, resolved, and reopened issues.

## Historical Classification Checklist

- [ ] Report is tied to the exact commit and branch.
- [ ] Baseline and the tool's new-code definition are established.
- [ ] Checked whether the issue sits in changed code or is newly detected in legacy code.
- [ ] Inspected issue history, fingerprint, and prior status.
- [ ] Distinguished the same issue returning from a similar issue at another spot.
- [ ] Pre-existing issues are prioritized by risk rather than ignored for being old.
- [ ] Fixes link to PR/commit and are verified via analysis/tests.
- [ ] Baseline, rule, and scope changes are documented.
- [ ] Dashboards and backlogs separate new, pre-existing, resolved, and reopened issues.

## Conclusion

New issues reflect defects introduced in changed code relative to a baseline; pre-existing issues are prior problems managed by risk; reintroduced issues are resolved problems that return or resurface after a change. This classification differs from bug, code smell, and vulnerability, which describe a finding's nature. When teams govern baselines clearly, use PR analysis to block new issues, maintain a backlog for quality debt, and link reopened issues to fix history, CI reports accurately show the impact of each change and support continuous quality improvement over time.
