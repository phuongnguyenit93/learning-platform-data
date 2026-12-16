# Never Assume Code Outside the Evaluation Period Is Risk-Free

In continuous quality inspection, teams often emphasize new code: code added or modified in commits, pull requests (PRs), or the period since a reference milestone. This practice prevents new problems from entering the product without forcing every change to immediately solve all accumulated quality debt. However, a passing quality gate on new code does not prove that old code is safe, maintainable, or defect-free.

Code outside the evaluation period can still harbor bugs, vulnerabilities, code smells, untested logic, and outdated assumptions. It may remain untouched in the current PR yet still run in production, process real data, or be invoked by new features. The age of a piece of code—and whether it falls inside the new-code scope—is not proof of safety.

Teams need two parallel perspectives: tightly controlling new code so quality debt does not grow, and managing legacy code risk using data, exposure, change history, tests, and remediation plans. Legacy code does not necessarily need a full rewrite, but it must be evaluated by real-world impact and never treated as exempt from inspection.

## What Does "Outside the Evaluation Period" Really Mean?

In many analysis tools, new code is code identified as new relative to a configured baseline or time period. The remainder is often called overall code, existing code, or legacy code. This is a scoping split so reports and quality gates can focus on current changes.

Code outside the evaluation period may be:

- Code existing before the project's baseline.
- Code in modules untouched by the current PR.
- Code written years ago that still executes in production.
- Code where issues were newly surfaced after the team enabled additional rules or expanded analysis scope.
- Infrequently edited code that still handles sensitive data, access permissions, or critical transactions.

"Outside the evaluation period" describes only the relationship between that code and the comparison baseline. It says nothing about the code's quality, severity, exploitability, or operational condition.

### New Code and Overall Code Serve Two Different Goals

New code helps answer: did the current change add issues or degrade quality criteria? Overall code helps answer: what issues exist across the entire system and what risks remain?

| Perspective | New Code | Code Outside Evaluation Period / Legacy Code |
|---|---|---|
| Goal | Prevent new quality debt from arising | Understand and reduce accumulated risk |
| Scope | Diff, branch, commit, or configured new-code period | Remaining code within overall analysis scope |
| Common controls | Quality gates in PRs and CI | Overall dashboards, backlogs, scheduled scans, and remediation plans |
| Decision | Should this change proceed per policy? | Which issues need fixing, when, and how? |
| Interpretation risk | May overlook old issues if watching only new-code gates | May underestimate risk if assuming old code is stable |

The two views complement each other. Controlling only new code lets legacy quality debt keep harming production. Trying to fix every legacy issue before building anything new delays valuable changes and leaves incoming issues unchecked. A balanced, transparent policy is needed.

## Why Can Legacy Code Still Carry High Risk?

Code may go untouched for a long time while still being called millions of times, handling sensitive data, or sitting on an externally reachable path. Several factors keep legacy code risk alive:

### Code Still Runs and Serves Critical Business Flows

Code age does not change runtime behavior. If a pricing function miscalculates an edge case, that bug still affects today's transactions even if written years ago. If an endpoint lacks an authorization check, users can still access data beyond allowed boundaries.

Legacy code often underpins multiple business flows. A defect in a shared component can have broader blast radius than a bug in a brand-new feature, even if that component rarely changes.

### Security Context Changes Over Time

A design once considered acceptable can become risky when the product adds APIs, changes permission models, connects to new systems, or processes new data types. An internal path previously restricted to a trusted network may become reachable via a public gateway after an architecture shift.

Threats, attack techniques, and data protection requirements also evolve. Thus, unchanged code still needs re-evaluation when trust boundaries, deployment environments, or exposure change.

### Dependencies and Surrounding Environments Keep Changing

Application source code may sit still while dependent libraries, runtimes, operating systems, server configs, or external services upgrade. An older dependency version can receive a newly disclosed vulnerability. An API once honoring an old contract may change behavior after a downstream service upgrades.

Therefore, not editing source code during the evaluation period does not mean the running component retains the same risk level.

### Old Tests May No Longer Represent Current Behavior

Tests that once passed may cover only scenarios known when they were written. As business rules, data, and integrations evolve, those tests can miss new edge cases. A module with high coverage from years ago can still lack tests for critical call paths added later at higher layers.

Coverage also does not prove assertions verify the right outcomes. Code executed by tests that fail to assert required behavior can still let defects slip through.

### Legacy Design Can Make New Changes Hard to Keep Safe

A module with tight coupling, duplicated logic, or unclear responsibilities may introduce no new issues this period, yet still raise the cost and risk of every subsequent edit. Code smells in legacy code often act as defect amplifiers when teams add features or fix incidents.

## A Passing Quality Gate Is Not a Safety Certificate for the Whole Repository

Quality gates are typically configured to evaluate conditions on new code. For example, a gate may require new-code coverage above a threshold, zero new blockers, and new duplication within limits. When all conditions pass, the accurate conclusion is that the change satisfied configured criteria within the new-code scope.

That gate does not automatically prove:

- No vulnerabilities remain in legacy code.
- Every module and file in the repository was thoroughly analyzed.
- Backlog issues have been resolved.
- Dependencies, secrets, deployment configs, and runtimes are all safe.
- Critical business flows all have proper tests.
- Legacy code is bug-free simply because it stayed out of the diff.

For instance, a PR modifying only a lookup page UI might pass the new-code gate. Meanwhile, a long-standing authentication module still holds an open vulnerability. The PR gate outcome does not alter risk inside the authentication module. If the team looks only at green PRs and the new-code dashboard, they can miss a system-wide exposure.

When communicating results, use precise language: "quality gate conditions on new code passed" rather than "the repository is clean" or "the system has no risk."

## Signals to Evaluate in Legacy Code

Not all legacy issues share the same priority. Teams must examine both finding type and real-world context.

### Vulnerabilities and Security Hotspots

Confirmed vulnerabilities in legacy code still need remediation based on exploitability, exposure, required privileges, and affected data. Do not lower priority simply because the issue predates the baseline.

Security hotspots must be reviewed in current context. Code once confirmed safe may need re-review if data sources, call paths, access permissions, or deployment setups changed. Past reviews are not permanent exemptions.

### Bugs and Business Logic Defects

Old bugs may remain undetected because trigger conditions are rare, production data never hit that case, or tests lacked coverage. Inspect logs, incident reports, user feedback, input conditions, and data impact.

### Code Smells, Duplication, and Complexity

Legacy maintainability issues can make changes hard to test or prone to regressions. Prioritize areas that change often, cluster many related issues, have incident histories, or sit on critical business flows. Do not refactor every smelly snippet just to lower a count.

### Low Coverage or Missing Test Data

Low coverage in legacy code can signal areas needing tests, though it must be read alongside criticality, complexity, defect history, and churn. A rarely called function handling refunds or permissions can matter far more than a frequently called utility helper.

### Dependencies, Configs, and Auto-Generated Code

Some risks do not live directly inside application source lines. Outdated dependencies, weak security configs, exposed secrets, or generators producing unsafe code can all impact legacy components. Combine source analysis with dependency scanning, secret scanning, config checks, and other appropriate controls.

## Mapping Risk for Code Outside the Evaluation Period

To manage legacy code, teams need to know which areas exist, who owns them, and how critical they are. Never rank remediation purely by file age or issue count.

An area risk profile can record:

| Attribute | Question to Answer |
|---|---|
| Module and function | Which business capability does this area serve? |
| Owner | Which team understands and owns the module? |
| Criticality | Which transactions, data, or operations suffer if this fails? |
| Exposure | Is it reachable from the Internet, internal networks, batch jobs, or restricted flows? |
| Processed data | Does it handle personal, financial, authentication, or sensitive data? |
| Dependencies | Are libraries or runtimes outdated, unsupported, or carrying security alerts? |
| Change history | Does the module change often or have frequent revert commits? |
| Incident history | Have there been bugs, incidents, or security alerts? |
| Test evidence | Are there tests for main flows, edge cases, and known defects? |
| Backlog issues | Are there open bugs, vulnerabilities, smells, or hotspots? |

This mapping helps teams spot old yet high-risk modules while avoiding sinking effort into high-count, low-impact issues.

### Assessing by Likelihood and Impact

A qualitative risk model can help organize work. Evaluate at least two dimensions:

- **Likelihood of occurrence or exploitation:** exposure, trigger conditions, ease of exploitation, change frequency, and existing safeguards.
- **Impact:** effects on users, data, finances, availability, compliance, and recoverability.

Teams can start with high, medium, and low tiers for initial prioritization. Avoid turning arbitrary multiplications into precise-looking risk scores without calibrated data. For vulnerabilities, consider dedicated security factors and organizational risk-management processes.

| Suggested Priority | Typical Characteristics | Handling Approach |
|---|---|---|
| Urgent | Exploitable or high impact on an exposed flow | Assess immediately; mitigate or remediate per incident/security process |
| High | Significant impact on functionality or data; critical, heavily used module | Schedule in nearest plan; assign owner and target date |
| Medium | Real issue with bounded impact or likelihood | Backlog by area and change opportunity |
| Low | Mainly maintainability improvement, minor impact in current context | Address when refactoring or editing related code |

This is a reference way to organize work. Tool-assigned severity, actual risk level, and backlog priority should be tracked as separate fields.

## Do Not Ignore Legacy Code When Changes Touch It

A practical rule is that when a PR modifies an area of legacy code, the team should assess related issues in that area. You do not have to fix every issue across the repository, but you should not keep expanding code with known risks unexamined.

For example, a PR adds an export feature using a legacy module that has an open authorization-check warning. Even though the warning is not on new lines, the change adds another caller into that module. The team should inspect access permissions and data flows across the integration and add tests for unauthorized roles and out-of-scope access.

Apply these conventions:

- When editing an old function directly, fix issues tied to the behavior the PR is changing.
- When adding callers to a module with unreviewed vulnerabilities or hotspots, assess risk before expanding usage.
- When changing APIs or data contracts, review legacy callers and callees that could be affected.
- When refactoring duplicated areas, verify whether copies share business rules before merging them.
- When touching major code smells, consider small, test-protected refactors instead of letting scope expand uncontrollably.

Fixing legacy issues inside a PR can be recorded as quality debt reduction. Keep both outcomes clear: the PR introduced no new issues, and it resolved one or more backlog issues.

## Strategies for Addressing Legacy Code Without Halting Development

Legacy code can exceed what a team can fix in one phase. Break work down and tie remediation to evidence, risk, and change opportunities.

### Maintain the Baseline Without Turning It into an Immunity Zone

Baselines define new code and stop gates from being overwhelmed by historical issues. They do not delete old issues from overall reports or lower their risk.

Keep the baseline stable, record intentional shifts, and continue tracking overall code. If rule or scope changes surface more legacy issues, classify them by detection history instead of calling all of them newly introduced problems.

### Address Highest Risk First

Prioritize exploitable vulnerabilities, bugs impacting critical data or transactions, and areas causing frequent incidents. Low-impact code smells can wait, though they still need an owner or review plan.

### Fix Opportunistically During Changes

When a PR already touches an old function, it can be a good moment to resolve related issues since the developer has context and tests can update alongside. Still, bound refactor scope to avoid turning a small PR into an unreviewable mega-change.

### Run Targeted Improvement Campaigns

For modules with severe or widespread issues, run dedicated campaigns. Define scope, goals, owner, deadline, and verification criteria—for example, clearing confirmed vulnerabilities in the auth module or adding regression tests to error-prone refund flows.

### Protect with Tests Before Refactoring

Before altering legacy logic, determine current behavior and write tests for critical cases. Tests distinguish behavior-preserving refactors from unintended business changes. For untested code, characterization tests can capture current behavior before modifying, followed by tests verifying intended requirements.

### Track Dependencies and Configs in Parallel

Not every legacy risk is solved by source refactoring. Upgrading dependencies, rotating secrets, fixing configurations, tightening permissions, or changing architecture may fit better. Pick remedies based on root cause and evidence.

## Monitoring Legacy Code Health with Suitable Metrics

Dashboards should separate new code from overall code to avoid confusion. Trackable metrics include:

| Metric | Meaning for Legacy Code | Notes |
|---|---|---|
| Open vulnerabilities by severity | Known unaddressed security risks | Inspect exploitability, exposure, and affected data |
| Open bugs | Issues that may cause wrong behavior | Prioritize by business impact and reproducibility |
| Code smells and duplication | Accumulated maintenance cost | Check distribution across modules and high-churn areas |
| Coverage on legacy code | Execution level of measured code | Do not treat coverage as proof of strong test assertions |
| Issue age | Time from detection to present or resolution | High age does not automatically equal high risk, but can indicate neglect |
| Exception lifetime | How long a risk has been accepted or waived | Review overdue or unowned exceptions |
| Verified issue resolution rate | Evidence-backed debt reduction | Count only issues backed by proper scan/test results |
| Reopened issues | Problems returning after fixes | Investigate root cause and fix quality |

Never watch total issue count alone. Counts can spike after enabling new rules or expanding scope even when code quality did not suddenly worsen. Log config changes, analyzer versions, and baselines to interpret trends accurately.

### Track Both Risk Levels and Remediation Capacity

A useful dashboard helps teams see which issues matter, which have owners, which are pending, which are waived, and which are verified fixed. Counts without clear status and accountability rarely drive action.

Watch trends by module and issue group. For instance, a module with many open bugs and very few edits may need a dedicated campaign; a module with fewer issues that changes often and suffers regressions may need priority testing and refactoring.

## Example: PR Passes Gate While Legacy Module Still Holds a Vulnerability

An e-commerce system has an `account-service` module handling login and session management. Built long ago, it carries an open vulnerability related to permission checks when accessing resources. Meanwhile, the team is improving search features in the `catalog` module.

A new PR only adds search filters. Analysis on new code shows coverage meets the threshold, zero new blockers, and duplication stays within limits. The quality gate passes. This result confirms the search PR satisfies configured new-code criteria.

The vulnerability in `account-service` still exists. It did not disappear just because the PR left that module untouched and the new-code gate ignored it. The team must keep the issue in the security backlog, verify exposure and ownership, assess mitigations, and plan a dedicated fix and verification.

If the new search feature calls `account-service` to fetch user data, the team must evaluate that integration path too. When a change expands usage of a module with known risks, review scope must cover that interaction even though the original issue sits in legacy code.

This example shows two truths can coexist: the current PR passed its new-code gate, while the product still holds a security risk needing action. Reports and release decisions must reflect both per organizational policy.

## Example: Legacy Code Unchanged While Dependency Gets a New Advisory

A Java service has source files unchanged for months. An XML-processing library has been declared in the build file for a long time. After a new vulnerability is disclosed for that library version, dependency scanning raises an alert.

This is not a new problem created by a source commit, yet the risk became known in the current period. The team must inspect the deployed version, exploitability in actual usage, patched versions, and compatibility risks. They can upgrade the dependency, apply mitigating settings, or isolate the usage path while awaiting a patch.

This case illustrates that detection time and code-introduction time are distinct concepts. Never dismiss alerts from the backlog simply because a dependency was added long ago.

## Misconceptions to Avoid

- **Passing new-code gate means the whole system is safe:** gates evaluate only configured conditions and scope.
- **Unchanged code means no new risk:** threats, dependencies, data, and environments can change.
- **Old issues do not need fixing:** severe vulnerabilities or bugs can still affect production.
- **Rarely changed code is low-risk code:** change frequency does not reflect exposure or impact.
- **High legacy coverage proves thorough tests:** coverage does not evaluate assertion quality or test relevance.
- **Scanning once when setting a baseline is enough:** scopes, rules, dependencies, and environments change, so re-scan on schedule and key events.
- **Forcing all legacy issues into every PR gate:** can stall development without separating risk and responsibility.
- **Fixing issues only when someone complains:** absence of past incidents does not mean failure cannot happen.
- **Hiding old issues from dashboards:** destroys visibility into risk and quality debt.
- **Refactoring an entire module just to lower smell counts:** large untested changes can introduce regressions and hinder verification.

## Operating Conventions to Avoid Neglecting Legacy Code

Teams can agree on these practices:

1. New-code quality gates protect current changes; overall-code dashboards keep surfacing backlog issues.
2. Never use code age, detection date, or being outside the baseline to automatically lower severity or close issues.
3. High-impact vulnerabilities and bugs are evaluated by real risk even inside legacy code.
4. Every significant backlog issue has an owner, status, priority, and either a remediation plan or a documented risk acceptance.
5. When a PR modifies or expands calls into problematic legacy code, review must inspect related risks.
6. Run repository-wide analysis on a schedule or whenever rule, dependency, scope, or architecture shifts could alter results.
7. Combine source analysis with dependency scanning, configuration checks, testing, and appropriate reviews.
8. Record baselines, profiles, scopes, and tool versions to explain metric fluctuations.
9. Close issues only with confirming evidence; exceptions require rationale, approvers, and review dates.
10. Periodically review the backlog by module and risk to adjust improvement plans.

## Checklist for Evaluating Code Outside the New-Code Period

- [ ] Exact active baseline and new-code definition are known.
- [ ] Passing quality gates are not interpreted as repository-wide certification.
- [ ] Overall-code dashboards still display backlog issues and analysis scope.
- [ ] Legacy vulnerabilities, bugs, and hotspots are reviewed in current context.
- [ ] Checked whether dependencies, runtimes, configs, or trust boundaries changed.
- [ ] Critical code areas have owners and adequate test evidence.
- [ ] Significant backlog issues have priorities and remediation plans or risk decisions.
- [ ] PRs touching legacy code inspect related issues in that area.
- [ ] Overall analysis re-runs on schedule or after major changes.
- [ ] Exceptions and closed issues have evidence, owners, and an audit trail.

## Conclusion

Separating new code from legacy code is a way to organize inspection scope, not a split between safe code and dangerous code. A passing quality gate on new code confirms only that current changes met configured criteria; it does not eliminate bugs, vulnerabilities, code smells, or dependency risks in legacy code. Teams must keep observing overall code, map risks, prioritize by impact and exposure, fix old issues opportunistically, and verify with analysis, tests, and reviews. When new-code controls and legacy management run in parallel, quality improves change by change while historical risks remain visible and responsibly managed.
