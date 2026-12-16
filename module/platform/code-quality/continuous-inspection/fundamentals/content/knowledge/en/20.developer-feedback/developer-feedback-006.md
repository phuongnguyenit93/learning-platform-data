# Distinguishing Errors to Fix Immediately from Information to Review

A continuous inspection tool can return many types of results: errors likely to make the program behave incorrectly, security vulnerabilities, warnings about coding style, quality metrics, and improvement suggestions. Not every result needs to block a pull request (PR), and not every warning carries the same urgency.

Developers need to know which results require action before merging, which require further verification, and which merely provide information for consideration. If every warning is treated as a critical error, the team wastes time handling noise and gradually ignores notifications. If every finding is merely advisory, critical bugs can enter the main branch.

In continuous inspection, useful feedback must help recipients understand the issue, severity of impact, evidence, next action, and completion criteria. This lesson covers how to classify findings, distinguish severity from priority, triage issues, handle false positives and accepted risks, design quality gates, and improve feedback across commits, PRs, and CI.

## 1. Two Groups of Results: Actionable vs. Informational

You can start by distinguishing two broad groups:

- **Actionable finding:** a result pointing out a concrete issue that needs to be resolved, verified, or given an explicit decision. It typically has a location, rule, evidence, and next action.
- **Informational finding:** a result providing signals, trends, or recommendations for developers to understand and consider. It does not necessarily require an immediate fix or block a merge.

This is an action-oriented grouping. It does not replace issue types defined by the analyzer such as bug, vulnerability, or code smell.

| Feedback Group | Meaning | Common Action |
|---|---|---|
| Errors to fix | Evidence of incorrect behavior or requirement violation | Fix and test before merge per policy |
| Security risks | Potential exploitation or data exposure | Investigate, remediate, or apply risk-acceptance workflow |
| Needs review | Signs of risk requiring human context verification | Review data flow, access control, or API usage |
| Maintainability warnings | Code may be hard to understand or modify | Assess impact; may schedule into improvement plan |
| Measurement info | Reports coverage, duplication, complexity, or trends | Use as data to inform decisions |
| Suggestions | Proposes an alternative way of writing or optimizing | Consider if clear benefit exists |

A finding can change groups after investigation. For example, a null-access warning may initially appear to be a real bug, or turn out to be a false positive if reliable null checks exist at an upstream layer. A security hotspot may require review before concluding whether a vulnerability exists.

## 2. Classifying by the Nature of the Finding

Tools often use different finding categories. Exact names and definitions depend on the analyzer, so read the rule description rather than inferring from the label alone.

### 2.1. Bug or Correctness Issue

A bug is an issue that can cause the program to behave incorrectly compared to requirements or contracts.

Examples:
- Potentially dereferencing a null value.
- Using the wrong operator in a boundary condition.
- Skipping an error-handling branch.
- Calculating money or state incorrectly.
- Reading/writing inconsistent data.
- Resource not closed on an execution path.

If evidence shows the bug can occur in a real flow with significant impact, this is typically a finding that must be addressed before merge or release.

However, not every bug finding has the same urgency. A bug in uncalled dead code and a bug causing data loss in a payment flow require different prioritization. Verify likelihood and impact scope.

### 2.2. Vulnerability

A vulnerability is a weakness that can be exploited to affect security, such as unauthorized access, code execution, data leakage, or service disruption.

Examples:
- SQL injection.
- Insufficient authorization checks.
- Insecure use of secrets.
- Unsafe deserialization.
- Path traversal.
- Passwords or tokens written to logs.

Security findings must be handled per the organization's security policy. When there is exploitable evidence or severe impact, prioritize highly and potentially block merge. If unclear, investigate with the security owner; do not downgrade to informational simply because it is not immediately reproduced.

### 2.3. Security Hotspot or Security Review Point

Some analyzers distinguish vulnerabilities from security hotspots. A hotspot is a location needing human inspection to determine whether the usage is safe.

For example, calling a dynamic query API may be valid if input is strictly constrained and sanitized, or it may lead to injection. The analyzer may flag the location for review rather than asserting a confirmed vulnerability.

Review outcomes should be recorded clearly:
- Safe: evidence shows usage satisfies controls.
- Vulnerable: requires remediation.
- Needs investigation: insufficient information to conclude.

Status names may vary by tool. Do not automatically treat a hotspot as a confirmed vulnerability, nor skip reviewing it.

### 2.4. Code Smell or Maintainability Finding

A code smell indicates structures that can make code harder to understand, test, or change. Examples:
- Method that is too long or has many branches.
- Class with too many responsibilities.
- Duplicated logic.
- Tight coupling between modules.
- API or library nearing deprecation.
- Hard-to-read conditional structures.

Code smells usually do not prove the program is running incorrectly. They can add maintenance cost or increase the likelihood of future bugs. Teams should prioritize by change frequency, impact, defect history, and remediation cost.

### 2.5. Metrics and Measurement Information

Coverage, duplication, complexity, lines of code, or finding trends are indicators describing codebase state.

A metric is not automatically an error. For example:
- Decreasing coverage may indicate tests have not kept pace with changes.
- Increasing duplication may suggest logic was copied.
- Increasing complexity may make testing and review harder.
- Increasing LOC may reflect new features, not necessarily a problem.

Metrics must be interpreted by scope and context. Do not create a critical finding solely because a number changed without clear impact or policy thresholds.

### 2.6. Informational Notices, Suggestions, and Compatibility Warnings

Some results merely inform:
- An API will be deprecated in a future version.
- A newer dependency version exists.
- An alternative phrasing might be more readable.
- A configuration is suboptimal.
- A test or source set is not covered by reports.

This information is useful for technical planning, but usually does not need to block a PR unless it creates a current risk or violates a mandatory policy.

## 3. Severity, Priority, and Confidence Are Three Different Concepts

An inherently severe bug does not necessarily have a high probability of occurring in every environment. A medium-severity finding may need early handling if it sits in a heavily used flow. Distinguish three evaluation dimensions.

- **Severity:** magnitude of consequences if the issue occurs.
- **Priority:** urgency to address first in the current context.
- **Confidence:** level of certainty that the finding is accurate and describes a real issue.

| Attribute | Question | Example |
|---|---|---|
| Severity | If it happens, how serious is the consequence? | Sensitive data exposure has high severity |
| Priority | When and does it need immediate handling? | A finding in a public endpoint may get high priority |
| Confidence | Is the evidence certain enough? | An analyzer tracing clear source-to-sink has high confidence |

Do not automatically equate analyzer severity with priority. Priority must also consider:
- Likelihood of exploitation or occurrence.
- Exposure of the endpoint or component.
- Value and sensitivity of the data.
- Number of affected users or services.
- Whether a safe workaround exists.
- Cost and time to remediate.
- Regulatory requirements or internal policies.
- Whether the finding is in new code or legacy code.

### 3.1. Illustrative Matrix

| Severity | Confidence | Typical Handling Consideration |
|---|---|---|
| High | High | Handle urgently, usually blocks merge/release |
| High | Low/medium | Investigate immediately, keep in needs-review status; do not ignore just because uncertain |
| Medium | High | Prioritize by exposure and change frequency |
| Low | High | Schedule or fix when touching that area of code |
| Low | Low | Verify, tune the rule, or record as informational |

This is a discussion framework, not a universal severity policy for all organizations. Vulnerabilities, privacy, safety, and compliance may require dedicated workflows.

## 4. Determining Whether a Finding Is Actionable

An actionable finding must provide enough information for a developer to understand and execute the next step.

Elements that should be present:
1. **Location:** file, line, method, class, or module.
2. **Rule:** name and description of the violated condition.
3. **Evidence:** code snippet, data path, branch, or relevant condition.
4. **Impact:** incorrect behavior or potential risk.
5. **Handling guidance:** fix suggestion or verification question.
6. **Level:** severity, priority, or review status.
7. **Links:** rule documentation, issue, or full report.

Example of a weak message:

~~~text
Code quality issue found.
~~~

Better message:

~~~text
Possible null dereference in OrderService.submit().
The customer returned by customerRepository.findById() may be null
when the identifier is unknown. Add an explicit not-found path or
use an API that returns an optional result. Add a test for an unknown ID.
~~~

The second message provides location, condition, impact, and action to consider. The developer can inspect directly without having to learn the entire rule from scratch.

### 4.1. When a Finding Lacks Sufficient Evidence

If the analyzer only provides a general signal, indicate a needs-review status rather than presenting it as a confirmed bug.

Examples:
- "Review whether this endpoint checks tenant ownership before returning the record."
- "This method has several nested decisions; review whether the branches represent separate business rules."
- "Coverage decreased in this package. Check whether new error paths need tests."

Messages should distinguish what the tool knows from what the developer needs to verify.

## 5. Triage Process: From Finding to Action

Triage is the process of classifying and deciding the next step. It keeps developers from treating every finding the same way.

### 5.1. Triage Steps

1. **Read the finding:** understand the rule, location, and condition.
2. **Verify context:** inspect callers, input data, permissions, dependencies, and tests.
3. **Assess accuracy:** is the finding a real issue, false positive, or unclear?
4. **Assess impact:** consequences, exposure, frequency, and scope.
5. **Determine action:** fix immediately, review, create debt item, accept with time limit, or close as false positive.
6. **Assign owner:** appropriate developer, reviewer, security owner, or maintainer.
7. **Verify result:** test, re-analyze, and update status.

### 5.2. Decision Matrix

| Conclusion After Triage | Action | Quality Gate |
|---|---|---|
| Real bug, severe impact | Fix and verify before merge | Usually blocks |
| Unclear security risk | Escalate for specialist review, do not bypass unilaterally | Per security policy |
| Real issue, low impact | Create task and prioritize in plan | May be non-blocking |
| Code smell without direct impact | Consider refactoring or monitoring | Usually advisory |
| Evidenced false positive | Document reason and close per workflow | Does not block once verified |
| Accepted risk | Record owner, mitigation, and review date | Per approval decision |
| Insufficient info | Keep in needs-investigation status | Does not auto-pass if required check |

### 5.3. Example Triage Flow

~~~mermaid
flowchart TD
    A[Receive finding] --> B[Read rule and context]
    B --> C{Is finding reliable?}
    C -- No --> D[Gather false-positive evidence]
    C -- Unclear --> E[Route for review or investigation]
    C -- Yes --> F[Assess severity and exposure]
    F --> G{Blocking risk?}
    G -- Yes --> H[Fix and test]
    G -- No --> I[Plan or treat as advisory]
    H --> J[Re-run analyzer and tests]
    J --> K[Review results and close finding]
    D --> L[Record reason and status]
    E --> M[Keep needs-verification status]
~~~

## 6. Errors to Fix Immediately: Defining Blocking Conditions

Not every error must block every PR. However, certain issue groups require handling before merge because they can cause major consequences or violate policy.

Examples of blocking conditions:
- Required tests fail.
- Compilation or type checking fails.
- Severe vulnerability exploitable in a deployed flow.
- Authorization defect allowing out-of-scope data access.
- New finding violating a mandatory quality gate rule.
- New secret committed to the repository.
- New-code coverage below agreed threshold for critical modules.
- Dependency prohibited by security or license policy.

These conditions must be defined according to system type and risk. Do not block on every style warning or every code smell, as doing so can make the pipeline lose usefulness.

### 6.1. Test Failures and Analyzer Errors Differ

A test failure is evidence that a test did not pass; inspect assertions and stack traces. An analyzer finding is a rule check result; it may be a real issue or a false positive. A tool error means the analyzer could not finish; it proves neither good nor bad code.

CI should distinguish:
- Test failure.
- Quality violation.
- Security review required.
- Analyzer/infrastructure error.
- Missing report.
- Passed.

Never turn tool errors or missing data into Passed. If a required check could not run, the status must indicate no conclusion yet.

### 6.2. Fixing Immediately Does Not Mean Fixing Hastily

For severe errors, prioritize fast turnaround while still:
- Identifying root cause.
- Writing a reproduction test or equivalent check.
- Fixing according to the exact contract.
- Reviewing the change.
- Running relevant tests and scans.
- Verifying no regression was introduced.

A quick fix without tests or review can introduce a second bug while fixing the first.

## 7. Information to Review: Do Not Turn Advisories into Mandatory Tasks

Some feedback provides value by offering trends and suggestions without requiring immediate fixes.

Examples:
- Slight complexity increase in a rarely changed function.
- Duplication across two snippets that may belong to two separate policies.
- Coverage decrease in a package where new branches are not on a critical path.
- Dependency has a newer version while current version remains supported.
- API is deprecated without an imminent removal deadline.
- A conditional structure could be written more readably.

Developers can:
- Acknowledge and record.
- Investigate further.
- Create a debt item.
- Fix while modifying that area of code.
- Propose rule tuning if the finding is unsuitable.
- Track the metric in subsequent analyses.

Advisory info should include clear guidance to avoid automatically creating backlog items for every signal.

### 7.1. Advisories Still Need Context

A suggestion should not just say "complexity high". It should state:
- Metric and measurement scope.
- Current value and reference threshold.
- Trend compared to baseline.
- Relevant method/class/module.
- Reason review is needed.
- Suggested question or next step.

Example:

~~~text
Cognitive complexity increased from 8 to 14 in OrderPolicy.evaluate().
Review whether the new branches represent independent business rules.
This is advisory and does not block the PR under the current profile.
~~~

Such a message helps developers understand degree and intent without making it feel like a confirmed runtime error.

## 8. Example Classification of Common Findings

| Finding | Initial Classification | Appropriate Action |
|---|---|---|
| Potential null dereference in an active endpoint | Bug candidate | Verify data path, test, and fix if reachable |
| SQL injection on untrusted input | Security vulnerability candidate | Investigate immediately, high priority, fix with safe queries |
| Security hotspot on sensitive API call | Needs security review | Verify source, sink, and controls |
| Method complexity exceeds threshold | Maintainability/code smell | Review structure, tests, and change frequency |
| Duplication across two modules | Maintainability signal | Check shared meaning and reasons to change |
| Coverage dropped in new code | Measurement/policy finding | Inspect report, critical tests, and threshold |
| Newer dependency version available | Informational | Check security, compatibility, and upgrade schedule |
| Deprecated API with near removal deadline | Compatibility risk | Plan migration per deadline |
| Unused variable in auto-generated code | Potential noise | Verify scope and analyzer configuration |
| Build scan failed to connect to service | Tool/infrastructure error | Fix pipeline or re-run; do not treat as quality pass |

Initial classifications can change after reading context. This table does not replace triage processes or organizational policies.

## 9. False Positives, Accepted Risks, and Suppressions

These three decisions are frequently confused, leading to untrustworthy quality data.

### 9.1. False Positive

A false positive is a finding that does not reflect a real issue in the analyzed context.

For example, the analyzer warns a value may be null but fails to track an annotation or contract guaranteeing the value is always present. The developer must provide evidence such as:
- API contract.
- Validation at an upstream layer.
- Type invariant.
- Test proving the condition.
- Framework or wrapper documentation.

Do not mark a finding as false positive simply because you do not know how to fix it or do not want a red gate.

### 9.2. Accepted Risk

An accepted risk is a real issue where the team decides to continue bearing the risk within a defined scope. The decision needs:
- Description of the risk.
- Impact and reason not fixed yet.
- An owner and an approver.
- Mitigation if appropriate.
- Expiration date or re-review condition.
- Re-checking when the code path or context changes.

Accepted risk does not mean the finding was fixed.

### 9.3. Suppression

Suppression prevents the analyzer from reporting a finding in a scope. Use only when permitted by policy and when rationale is clear.

A suppression should:
- Be limited to the smallest location.
- Reference the finding or rule.
- State a concrete reason.
- Have an owner or reviewer.
- Have a review date if the issue is real.
- Not mask other findings of the same rule elsewhere.

Disabling a rule project-wide to eliminate a single warning reduces detection capability everywhere.

## 10. Designing Feedback So Developers Understand and Act

A good feedback loop must quickly and accurately answer: where is the problem, why does it matter, what to do, and how to verify.

### 10.1. Feedback in the Right Workplace

Feedback can be delivered via:
- IDE or pre-commit: easily detected and fast-to-fix bugs.
- Commit status: check results for a specific revision.
- PR inline comment: findings attached to code lines.
- PR summary: summary of tests, coverage, quality gate, and findings.
- CI log/artifact: detailed evidence for investigation.
- Dashboard: long-term trends and technical debt.

Not every finding needs a separate comment. A PR with hundreds of advisory comments is hard to review. Group findings by rule, file, or impact tier and show critical items first.

### 10.2. Good Feedback Content

A useful notification typically includes:

- Short title describing the issue.
- Exact location.
- Rule and reason for detection.
- Condition or evidence.
- Impact if left unaddressed.
- Fix guidance or review question.
- Blocking/advisory status.
- Link to documentation or report.

Avoid:
- Showing only cryptic rule codes.
- Using vague sentences like "bad code".
- Asserting a guaranteed bug when the analyzer only detected a possibility.
- Offering fix suggestions incompatible with the framework.
- Repeating the same finding across inline comments, summaries, and logs without hierarchy.

### 10.3. Blameless Feedback

Notifications should describe code behavior and risk, not judge the author.

Use:
- "This branch may return null when the record does not exist."
- "Request needs to verify tenant ownership before returning data."
- "Coverage for the new error-handling branch is absent from the report."

Avoid:
- "You wrote wrong code."
- "Developer doesn't know how to test."
- "This is bad code."

The goal is to help the author fix quickly and understand why, without degrading review communication quality.

## 11. Quality Gate: What Blocks and What Only Warns?

A quality gate turns selected conditions into a policy allowing or rejecting the next step. Gates should be designed so blocking severity is proportional to risk.

### 11.1. Blocking Conditions

A condition should block when:
- Risk is severe and sufficiently evidenced.
- Mandatory organizational requirements are violated.
- Tests or build fail.
- New code introduces disallowed findings.
- Required reviews are incomplete.
- Mandatory reports are missing or inconclusive.

### 11.2. Advisory Conditions

A condition can merely warn when:
- It is a maintainability recommendation.
- A metric changed without a mandatory threshold.
- A finding has low confidence and needs review.
- Legacy debt outside PR scope is being monitored.
- A dependency update is not yet due and has no confirmed risk.

### 11.3. Illustrative Policy Table

| Condition | Feedback | Blocks Merge? |
|---|---|---|
| Required unit tests fail | Failed | Yes |
| Build/compile fails | Failed | Yes |
| Confirmed severe vulnerability | Blocker/security review | Per policy, usually yes |
| Unreviewed security hotspot | Review required | Possibly yes |
| New-code coverage below mandatory threshold | Failed | Yes if policy applies |
| Method complexity rose without exceeding gate | Advisory | No |
| Slight duplication increase in new code | Advisory | No, unless policy dictates |
| Approved false-positive finding | Suppressed/accepted disposition | No |
| Analyzer service error | Error/incomplete | Must not count as Passed |
| Missing coverage report | Missing evidence | Per policy, usually cannot pass yet |

### 11.4. Gates Must Be Explainable

When a gate fails, developers need to know precisely:
- Which condition failed.
- Actual value vs. threshold.
- Measured code scope.
- Related findings.
- Remediation path or required reviewer.

A lone red icon does not help developers act. Gates should link to an investigable report.

## 12. Fast Feedback Without Creating Noise

Feedback that is too slow forces developers back into old context. Feedback that is too frequent or wrong causes them to lose trust.

Improve by:
- Running fast checks first, deep checks later.
- Highlighting new findings more prominently than historical findings.
- Merging duplicate notifications.
- Creating inline comments only for line-bound, actionable findings.
- Using summaries for metrics and advisories.
- Storing full reports for investigators to expand.
- Allowing structured false-positive feedback.
- Tracking ignored or long-lived suppressed findings.

### 12.1. Prioritizing by Timing

| Timing | Appropriate Feedback |
|---|---|
| While writing code | Lint, type errors, rules easily fixed immediately |
| On commit | Unit tests and fast analysis |
| On opening/updating PR | New findings, coverage, duplication, complexity, and quality gate |
| Before merge | Required checks, integration tests, and merge result |
| Scheduled | Full scan, dependency review, and debt trends |

Certain critical security checks or tests must run right on the PR even if they take longer. Tiering must never drop mandatory checks.

## 13. Measuring the Quality of the Feedback System Itself

Do not measure only finding counts; teams need to know whether feedback helps developers resolve issues effectively.

Track:

- **Actionability:** percentage of findings with clear handling guidance.
- **Precision:** percentage of findings verified as real issues in reviewed samples.
- **False-positive rate:** percentage of findings confirmed as false positives.
- **Time to feedback:** time from commit/push to developer receiving results.
- **Time to resolution:** time from finding confirmation to remediation.
- **Reopen/recurrence rate:** percentage of issues reappearing after closure.
- **Suppression age:** age of active exceptions.
- **Gate failure distribution:** which findings or conditions most often fail gates.
- **Developer response:** ratio of findings fixed, reviewed, accepted, or ignored.

Metrics need clear denominators and scopes. For example, precision is only meaningful when the team defines the reviewed sample and classification method. Do not use closed finding counts to evaluate individual productivity.

### 13.1. Finding Root Causes of Poor Feedback

If false positives rise:
- Check rule and analyzer versions.
- Inspect frameworks or internal wrappers.
- Adjust models or scopes.
- Improve rule documentation.
- Add human review before blocking.

If developers frequently ignore advisories:
- Check whether messages have enough context.
- Determine if advisories are genuinely relevant.
- Reduce duplication.
- Tie findings to impact and handling steps.
- Display only actionable items in PRs.

If feedback is slow:
- Inspect which tasks consume time.
- Cache dependencies and build outputs properly.
- Split fast checks and deep checks.
- Run in parallel when safe.
- Do not drop required checks just to turn the pipeline green faster.

## 14. End-to-End Example: A PR with Multiple Feedback Types

Suppose a PR adds an endpoint to view order history. The analyzer and CI return:

1. Unit tests for the service pass.
2. A finding about potential cross-tenant data access.
3. The new method has increased cognitive complexity.
4. Coverage on the order-not-found branch is low.
5. A dependency has a newer version, though the current version remains supported.

Do not treat all five results as one uniform group.

| Result | Classification | Action |
|---|---|---|
| Unit tests pass | Passing evidence | Keep report |
| Tenant ownership not checked | Security/correctness issue | Investigate and fix before merge if risk is confirmed |
| Complexity increased | Advisory maintainability | Review branches, consider extracting responsibilities |
| Coverage missing on not-found path | Test gap | Add test if branch belongs to a critical contract |
| Newer dependency version available | Informational | Add to dependency review schedule if appropriate |

### 14.1. Handling the Access Control Finding

The developer checks the endpoint and discovers the query filters only by order ID, not tenant. Current tests use users from the same tenant and therefore missed it.

Remediation:
- Add ownership check at the appropriate layer.
- Add tests for cross-tenant users.
- Verify no data is returned when denied.
- Re-run security analysis.
- Review contracts and logs so sensitive data is not exposed.

This is an actionable finding because it can affect access control.

### 14.2. Handling the Complexity Advisory

The developer inspects the branches and sees status classification could be extracted into a small policy. However, the current PR only adds one clearly named branch with full tests.

The reviewer can accept the current change and create a debt item if the structure is expected to grow further. There is no need to block the PR over a slight metric increase if it does not violate the gate and does not hurt comprehensibility.

### 14.3. Handling the Coverage Gap

The not-found branch is an API behavior that must be protected. The developer adds a test verifying status code, response body, and no data writes. Coverage rises, though the primary value is the test protecting the contract.

### 14.4. Handling the Dependency Advisory

The team checks release notes, security status, and compatibility. If there is no urgent risk, record it in the dependency review rather than upgrading outside the PR's scope.

This example shows that a single PR can include errors to fix, information to review, and passing evidence. Feedback must help developers prioritize properly.

## 15. Common Mistakes When Classifying Feedback

| Mistake | Consequence | Better Approach |
|---|---|---|
| Treating every warning as a blocker | Pipeline too noisy, developers ignore it | Classify by nature and policy |
| Treating every code smell as a runtime bug | Creates unnecessary pressure to fix | Interpret as maintainability finding |
| Treating security hotspots as confirmed vulnerabilities | Misjudges risk | Require review along data flow |
| Equating severity with priority | Ignores exposure and frequency | Evaluate context and impact |
| Treating low confidence as false positive | Misses unclear risks | Keep in needs-investigation status |
| Treating vanished findings as fixed | May be due to rule/scope change | Verify exact commit and report |
| Disabling rules to make PR green | Loses detection capability | Fix root cause or narrow exception |
| Making every advisory an inline comment | PR hard to read | Group and use summaries |
| Lacking handling guidance | Developers do not know what to do | Add evidence and next step |
| Using closed finding counts as personal KPIs | Encourages superficial handling | Measure quality and outcomes at team level |

## 16. Checklist for Reading and Handling Feedback

- [ ] Identify whether the finding is a bug, vulnerability, hotspot, code smell, metric, or informational notice.
- [ ] Read the rule description and detection condition.
- [ ] Check file, symbol, commit, and scope.
- [ ] Distinguish severity, priority, and confidence.
- [ ] Verify whether the finding can occur in a real execution flow.
- [ ] Assess impact on users, data, security, and operations.
- [ ] Decide on immediate fix, review, advisory, false positive, or accepted risk.
- [ ] Findings requiring fixes have appropriate tests or verification evidence.
- [ ] Security hotspots are reviewed by an accountable role.
- [ ] False positives have rationale and evidence.
- [ ] Accepted risks have owner, mitigation, and review date.
- [ ] Suppressions are narrowly scoped and reviewed.
- [ ] Quality gates distinguish violations, tool errors, and missing evidence.
- [ ] Advisories include context, impact, and next steps.
- [ ] Feedback is tied to the exact commit and report.
- [ ] New findings are distinguished from legacy debt.
- [ ] Remediation results are verified with a fresh analysis run.
- [ ] Teams monitor false positives, feedback latency, and recurring findings.

Distinguishing errors to fix immediately from information to review helps developers spend effort on issues with real impact. Bugs, vulnerabilities, and policy violations may need to block merge; security hotspots require review; code smells and metrics are usually signals to consider; false positives and accepted risks must be recorded accurately. When feedback clearly states location, evidence, severity, next action, and quality gate status, continuous inspection becomes a tool supporting decisions and quality improvement rather than a hard-to-use stream of alerts.
