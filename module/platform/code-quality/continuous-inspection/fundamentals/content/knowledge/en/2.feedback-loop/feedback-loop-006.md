# Turning Findings into Fixes or Justified Decisions

In the **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS** module, code quality inspection is integrated into commits, pull requests (PRs), and CI through rules, quality profiles, and quality gates along with coverage, duplication, and complexity metrics. These tools produce findings and measurement data; the value of the process emerges only when the team converts results into appropriate action.

A finding can lead to a code fix, additional tests, further investigation, a documented risk, or a decision not to act yet with clear justification. The feedback loop must ensure every result is reviewed, has an accountable owner, has a decision, and has a way to be verified. If reports are merely generated while warnings remain open indefinitely, continuous inspection becomes a metric-collection exercise rather than an improvement mechanism.

This lesson explains how to go from a finding to a decision, how to prioritize and assign work, how to verify post-fix results, and how to use accumulated data to improve rules, quality profiles, and quality gates.

## 1. The Feedback Loop from Finding to Improvement

A complete feedback loop may include the following steps:

1. **Intake:** record the issue, abnormal metric, or failed quality gate condition from the exact analysis run.
2. **Verify:** check whether the finding is valid, still active, and within the scope of code under review.
3. **Classify:** identify its nature, impact, scope, and time of introduction.
4. **Prioritize:** decide whether to fix immediately, schedule it, or investigate further.
5. **Assign ownership:** designate the responsible person, action, due date, and tracking location.
6. **Execute:** fix code, add tests, refactor, adjust configuration, or document an accepted-risk decision.
7. **Verify:** re-run tests and analysis on the new revision to confirm the result.
8. **Learn:** review trends, recurring causes, and adjust the workflow if needed.

~~~mermaid
flowchart TD
    A["Finding from CI / PR / report"] --> B["Verify and classify"]
    B --> C{"Is the finding valid?"}
    C -->|Unclear| D["Investigate further"]
    D --> B
    C -->|No| E["Record false positive / not applicable rationale"]
    C -->|Yes| F["Assess impact and prioritize"]
    F --> G{"Choose handling path"}
    G -->|Fix now| H["Assign owner and fix code"]
    G -->|Schedule| I["Create backlog / ticket with due date"]
    G -->|Accept risk| J["Record decision and approver"]
    H --> K["Re-test and re-analyze"]
    I --> K
    J --> L["Monitor conditions and review date"]
    K --> M{"Verification evidence passes?"}
    M -->|Yes| N["Close finding"]
    M -->|No| F
    E --> O["Preserve decision audit trail"]
    N --> P["Review trends and improve"]
    L --> P
    O --> P
~~~

Platforms may use different status names, such as Open, Confirmed, Resolved, Accepted, or Closed. The team must understand the actual semantics and transition rules of the tool in use; do not assume status names mean the same thing across products.

## 2. Intaking and Verifying Findings

Before assigning work, confirm the data describes the right code and the analysis run to be addressed. An issue may come from an old analysis, a different branch, or a commit that is no longer the current revision.

Minimum information to check:

- Project key and repository.
- Related branch or PR.
- Commit SHA of the analysis run.
- File path and finding location.
- Rule ID, description, and issue type.
- Severity or priority provided by the tool.
- New Code scope or overall codebase.
- Detection time and current status.
- Relevant quality profile and configuration if investigation is needed.

If a finding is attached to a line of code, open the exact revision to confirm that line still exists and context has not changed. An issue may have already been fixed in a new commit before the dashboard updated, or line positions may have shifted after refactoring.

### 2.1. Checking Validity

Read the rule and description to understand the trigger condition. Then examine surrounding code and determine:

- Does the code pattern actually satisfy the rule's condition?
- Is there any data or execution flow making the finding dangerous?
- Does the rule apply to the framework or library version in use?
- Is the code auto-generated or outside ownership scope?
- Is there new evidence showing the issue has already been addressed?

Do not close an issue solely because it cannot be reproduced immediately. Some rules detect risk from code structure without requiring runtime reproduction. Conversely, do not assume every warning is a true defect by default. Use the rule description, code context, and appropriate evidence.

### 2.2. Distinguishing Verification Outcomes

| Verification outcome | Meaning | Next action |
|---|---|---|
| Confirmed | The finding is accurate and its impact can be explained | Prioritize and assign owner |
| False positive | The rule misidentified the pattern in this specific context | Record evidence and handle per platform workflow |
| Not applicable | The rule is valid in general but does not apply to this component or situation | Record rationale, scope, and reviewer |
| Duplicate | The finding duplicates an already tracked issue | Link to the original issue and maintain one tracking item |
| Already fixed | Current code has resolved it, though results are not yet synced | Run or wait for analysis of the new revision, then confirm |
| Needs investigation | Not enough data to conclude | Assign an investigation task with clear questions and deadline |

Status names and marking capabilities depend on the platform. If the tool does not support a dedicated status, the team can store the conclusion in the agreed ticket or work management system.

### 2.3. Metric Findings Require Different Verification

Metrics do not always tie to a single line of code. Coverage drops, duplication increases, or complexity threshold breaches may require comparing across analysis runs.

When a metric shifts unexpectedly, check:

- Are the commit and code scope of the two measurements comparable?
- Was the coverage report generated and imported from the exact revision?
- Did source path, test path, or exclusions configuration change?
- Did the scanner version or metric calculation change?
- Did code changes genuinely worsen the metric, or only shift the measurement scope?

If input data is missing or wrong, fix the pipeline and regenerate results before assigning a refactoring task based on unreliable numbers.

## 3. Classifying Findings to Choose the Right Action

Classification helps the team understand what kind of work is required. Platforms may use different categories and severity scales; the table below outlines conceptual thinking.

| Finding type | Question to answer | Typically appropriate action |
|---|---|---|
| Bug or Reliability | Could the code cause wrong behavior or destabilize the system? | Fix logic, add reproduction test and regression test |
| Vulnerability | Is there an exploitable security weakness? | Assess risk, prioritize remediation, security test after fixing |
| Security hotspot | Does a code pattern needing human review actually create risk in this context? | Evaluate data flow, trust boundaries, and controls |
| Code smell | Does the current structure increase reading, modification, or maintenance cost? | Targeted refactoring, split responsibilities, or improve naming |
| Duplication | Do repeated blocks share the same meaning and change together? | Evaluate abstraction, or keep separate if responsibilities differ |
| Complexity | Does a function or component have too many paths or become hard to understand? | Separate responsibilities, simplify conditions, and add branch tests |
| Coverage drop | Which new code was not executed by tests? | Identify missing branches and add tests with suitable assertions |
| Coding conventions | Does the style deviate from agreed conventions? | Fix formatting, naming, or structure per project standard |

A single finding can span multiple categories. For example, an access-control function may simultaneously have high complexity and contain a permission-check bug. In that case, prioritize fixing behavior and security risk first, then refactor to improve maintainability while keeping tests that protect behavior.

## 4. Prioritizing Based on Risk and Evidence

Tool-assigned severity is an important input, but not the sole factor. The team must consider likelihood, impact, blast radius, and exposure.

A finding can be evaluated along these dimensions:

- **Impact:** consequences if the issue occurs, such as data corruption, service outage, information disclosure, or higher operational cost.
- **Likelihood:** does the trigger condition occur frequently in real usage flows?
- **Exposure:** can the code be called externally, process untrusted data, or sit on a critical path?
- **Scope:** is one function, one service, or multiple components affected?
- **Recency:** was the issue just introduced in the PR or has it existed for a long time?
- **Detectability and recoverability:** does the system have monitoring to notice and mitigate impact?

For instance, a new vulnerability in the authentication flow may need attention before an old code smell in an internal utility. A billing calculation defect capable of mischarging customers may merit high priority even if the tool rates it medium. A formatting warning in legacy code can wait for batch cleanup.

### 4.1. Reference Priority Matrix

| Priority level | Common signs | Remediation expectation |
|---|---|---|
| Urgent | Severe security or correctness risk capable of directly affecting users or data | Assess immediately, restrict release, or handle under incident response workflow |
| High | New issue on critical business flow, substantial likelihood and impact | Prioritize in the PR or nearest sprint |
| Medium | Maintainability, duplication, or complexity issue with clear impact but no immediate incident | Schedule with owner and due date |
| Low | Minor improvement, narrow scope, minimal impact | Group into appropriate maintenance work |

This is a reference framework, not the official severity scale of every tool. The team needs to map it to incident, security, and platform severity policies.

### 4.2. Prioritizing New Code and Legacy Technical Debt

For PRs, inspect new findings introduced by the current change first. This creates clear accountability for the change author and helps prevent technical debt from growing.

Legacy issues still need management. They can be placed in the backlog, scheduled by risk area, or addressed when touching related code. Do not let them vanish from view just because the PR gate does not inspect the entire codebase.

A practical approach is maintaining two tracks:

- **PR track:** address new issues and legacy issues exposed or worsened in risk by the current change.
- **Periodic improvement track:** steadily reduce legacy technical debt based on impact, change frequency, and maintenance cost.

### 4.3. Avoid Prioritizing by Count Alone

A PR with ten minor warnings is not necessarily riskier than one severe security warning. Issue counts also do not fully reflect quality because rules vary in impact and precision.

Prioritize by impact and context, and document the rationale when the team handles a lower-severity issue earlier because it blocks work or sits on a path currently under modification.

## 5. Assigning Ownership and Creating Completable Tasks

A finding becomes real work only when it has an accountable owner and a clear expected outcome.

A good ticket should include:

- **Evidence link:** project, branch, commit, analysis, rule, and finding location.
- **Problem description:** what happens and why it needs attention.
- **Impact:** risk or cost if left unfixed.
- **Scope:** affected files, components, and business flows.
- **Expected action:** fix logic, add tests, refactor, or investigate.
- **Completion criteria:** what evidence proves the work is done.
- **Owner and due date:** who is accountable and when it needs review.
- **PR link:** where the change is implemented and verified.

Avoid creating tickets titled merely "Fix code smell" or "Improve quality." The assignee needs to know location, cause, impact, and completion criteria.

### 5.1. Choosing an Owner

Work can be assigned based on:

- The PR author or someone who understands the change well.
- The component owner per `CODEOWNERS` or internal ownership conventions.
- The security team for issues needing deep evaluation.
- The platform team when the finding originates from CI or scanner configuration.
- The service tech lead when a trade-off decision is needed.

Not every warning should go to the same quality team. People with code and business context usually resolve issues faster; security or architectural issues need people with appropriate authority.

### 5.2. Defining Completion Criteria

Completion criteria must be verifiable. Examples:

- The rule no longer raises a finding on the new revision.
- A reproduction test that failed before the fix now passes after the fix.
- Regression tests cover the fault-triggering scenario.
- Coverage on new code meets the agreed target with meaningful assertions.
- Duplication drops after confirming blocks share the same responsibility.
- Complexity decreases without making control flow harder to follow.
- Exceptions are recorded with rationale, scope, and approver.

Do not treat moving a ticket status to Done as the sole evidence. Cross-check against the PR, test report, and new analysis run.

## 6. Choosing the Right Remediation Action

### 6.1. Fixing Bugs or Risks in Code

For bugs or vulnerabilities, identify the root cause and make the minimal change needed to eliminate the fault condition. Then add tests for the discovered scenario and related edge cases.

For example, an SQL query concatenating untrusted input directly must be converted to a parameterized mechanism suited to the library in use. Tests should verify valid data still returns right results and special inputs do not alter query structure.

### 6.2. Refactoring Code Smells and Complexity

For code smells, the goal is improving readability and modifiability. You can split functions by responsibility, pick names reflecting business meaning, reduce nesting, or clarify error paths.

Before refactoring, have tests protecting critical behavior. After refactoring, re-run tests to confirm results are unchanged. Do not break up functions merely to lower a metric if the design becomes fragmented or control flow becomes harder to trace.

### 6.3. Handling Duplication

When a duplication warning appears, verify whether the blocks implement the same business rule. If they share the same reason to change, move the logic into a shared function or component. If they are only syntactically similar yet have different responsibilities or change lifecycles, keeping them separate may be the better decision.

Completion criteria are not limited to reducing the duplication percentage. Reviewers need to verify the abstraction has a meaningful name, creates no excessive coupling, and preserves behavior.

### 6.4. Adding Tests When Coverage Is Low

Low coverage is a starting point to locate unexecuted code. Identify untested branches and assess their risk. Add tests with assertions checking necessary outcomes, states, or side effects.

If tests only pass through lines without verifying anything, coverage may rise without a corresponding gain in behavioral protection. Look at branch coverage, edge cases, and assertion quality together.

### 6.5. Fixing the Pipeline or Analysis Data

If metrics are missing or issues are inaccurate due to the pipeline, fix the root cause in source configuration, coverage reports, SCM metadata, or tool versions. Re-run on the exact commit to produce trustworthy data before concluding code needs fixing.

Do not file refactoring tickets based on empty coverage caused by an unimported report. Do not close issues based on an incomplete analysis.

## 7. When Not Fixing Yet: Decisions Must Be Justified

Not every finding needs an immediate fix. Warnings may be inapplicable, risks accepted, remediation costs higher than current benefits, or fixes dependent on upcoming architectural changes. Decisions not to fix must still have justification and an accountable owner.

### 7.1. False Positive

Use when the rule misidentifies a pattern in a specific context. Record:

- The condition the rule claims is occurring.
- Evidence in code showing that condition is false.
- Affected scope and relevant versions or configuration.
- Verifier and verification timestamp.

Where possible, provide an example or test proving the case. False positive must never be used simply because the team does not want to address a warning.

### 7.2. Accepted Risk

Use when the finding is real but an authorized owner decides to temporarily accept the risk. The record should state:

- Potential risk and impact.
- Reason for not fixing immediately.
- Existing mitigations.
- Acceptance scope and duration.
- Approver.
- Review condition or review date.

For example, a legacy component running only on an internal network might retain a maintainability or risk issue already bounded by other controls. The team needs to evaluate whether those controls genuinely reduce the risk and remain effective.

### 7.3. Deferred

Use when the issue is valid but scheduled for a later time. Include a linked ticket, owner, priority level, and review milestone. Without these details, "later" easily becomes indefinite postponement.

### 7.4. Won't Fix / Not Applicable

Some findings may not fit a component's architecture or conventions. State the rationale and scope clearly so others do not have to re-investigate. If context changes and invalidates the decision, the team needs a way to revisit it.

### 7.5. Example Decision Record

Illustrative structure:

~~~yaml
finding_decision:
  project: payment-platform
  rule: example-rule-id
  revision: a81f2c7
  finding: "Flagged processing pattern in refund-service"
  disposition: accepted_risk
  rationale: "Flow runs only in a restricted scope with additional controls"
  mitigation:
    - "Log and monitor processing executions"
    - "Restrict caller permissions for the component"
  owner: payment-platform-maintainer
  approved_by: service-owner
  review_by: 2026-07-31
~~~

This is an illustrative data model, not a mandatory schema of any specific platform. Do not place secrets or sensitive data into decision records.

## 8. Post-Fix Verification and Closing Findings

After making changes, re-run relevant steps on the new revision. Verification typically includes:

1. Inspecting the diff to ensure changes stay in scope and do not accidentally omit logic.
2. Running relevant tests, including reproduction and regression tests.
3. Generating the coverage report from the exact revision if this metric is used.
4. Running the scanner with the right project, branch/PR, and commit SHA.
5. Waiting for analysis completion and reading new results.
6. Confirming the issue is resolved or metrics shifted as expected.
7. Updating the ticket and issue status with evidence links.

Some platforms automatically transition issues to Resolved when no longer detected. Others require confirmation or retain issue history. Follow your tool's lifecycle model and team conventions.

### 8.1. Distinguishing Fixed, Resolved, and Closed

- **Fixed:** code has been modified to address the root cause.
- **Resolved:** new analysis results show the detection condition no longer exists or has been handled per platform rules.
- **Closed:** the owner or workflow confirms the issue no longer requires tracking.

These states may be combined or named differently across systems. What matters is having evidence from the new revision and never closing solely on verbal confirmation.

### 8.2. If the Finding Persists

If the scanner still reports the issue:

- Check whether the scanner analyzed the new commit.
- Confirm the rule and profile still apply.
- Check whether the old finding shares the same location or root cause.
- Check whether the change handled all relevant execution paths.
- Check whether additional tests or further investigation are needed.

If a finding reopens after being closed, treat it as a signal regarding fix quality or regression testing. Document the cause to prevent recurrence.

### 8.3. If Metrics Do Not Change as Expected

For example, duplication remains high after refactoring. The code may have been split yet the tool still recognizes identical blocks, or the analysis scope changed. Inspect the exact blocks counted as duplicated and check configuration before continuing to alter design.

For coverage, confirm the new report was imported and the New Code scope is correct. If tests were added yet coverage did not rise, tests may not execute the target branch or the report may exclude that file.

## 9. Feedback in PRs and Long-Term Technical Debt Management

### 9.1. Immediate Feedback in PRs

A PR is the right place to handle new findings because authors and reviewers still clearly understand the change context. A PR feedback loop should:

- Display issues attached to lines of code or diff sections.
- Show the rule and impact.
- Display test and quality gate status separately.
- Allow discussion or ticket linking if investigation is required.
- Re-run analysis after each significant revision.

The closer feedback is to code creation, the lower the cost of understanding and fixing tends to be. However, the team must avoid generating too many duplicate or low-value warnings that distract reviewers.

### 9.2. Managing Legacy Issues

Issues already existing on the main branch should be managed as technical debt. They can be categorized by component, risk level, change frequency, and maintenance cost. Areas that change frequently or belong to critical flows are typically worth prioritizing.

You do not need to resolve all technical debt at once. Plan by issue group, tie remediation to product work or targeted improvement pushes, and measure results after each phase.

### 9.3. Preventing Recurring Issues

When a class of issues repeats across multiple PRs, look for systemic causes:

- Is a rule disabled or configured too loosely?
- Do developers lack guidance or good examples?
- Can a template, helper, or standard library be added?
- Do current tests lack protective cases?
- Does the review checklist need a specific question added?
- Does the pipeline detect it early enough?

The goal is fixing the practice causing the issue to recur, rather than merely closing individual issues one by one.

## 10. Measuring Feedback Loop Effectiveness

To know whether the process produces improvements, teams can track several operational metrics:

| Metric | Interpretation | Usage |
|---|---|---|
| Time to triage | Time from detection until triaged | Spot warnings waiting too long for review |
| Time to remediate | Time from confirmation until fixed | Assess issue resolution capability |
| Issue aging | Age of open issues | Find neglected problems |
| Reopen rate | Ratio of resolved issues that reappear | Assess durability of fixes |
| False positive rate | Ratio of findings verified as false alerts | Review rules, profiles, or configuration |
| New issue trend | Trend of new issues over time | Assess quality of new changes |
| Gate failure causes | Common reasons gates fail | Identify workflow bottlenecks |
| Coverage/duplication/complexity trend | Metric trends within a stable scope | Track evidence-based improvement |

These metrics must be interpreted in context. Short time to remediate is not necessarily good if issues are closed without verification. A high false positive rate may stem from ill-fitting rules, or from inconsistent triage. Rising coverage is meaningless if assertions are weak.

Do not use closed-issue counts as the sole goal or to evaluate individuals. That encourages closing warnings without evidence. Combine operational metrics with fix quality, risk level, and developer feedback.

## 11. End-to-End Example: Catching a Swallowed Exception

A PR adds a refund flow. The scanner raises an issue because a `catch` block catches an exception from the payment service without logging it and returns a success status.

### Step 1: Verify

The reviewer opens the exact commit and reads the rule. The code shows the exception is indeed swallowed, while product requirements state failed transactions must be logged for reconciliation. The finding is confirmed.

### Step 2: Prioritize

The issue affects the ability to detect failed transactions in a financial flow. The team assigns high priority and requires fixing in the PR.

### Step 3: Assign

The ticket links project, PR, commit, rule ID, code location, and completion criteria. The PR author owns the fix alongside the payment-flow reviewer.

### Step 4: Fix and Test

The developer updates error handling to record a pending or failed status per the service contract. Tests are added for service error, timeout, and success response cases. Tests verify stored status and return values.

### Step 5: Re-analyze

CI runs tests and the scanner on the new commit. Relevant tests pass, the issue disappears, and the quality gate passes. The reviewer inspects the diff, test report, and new analysis before closing the ticket.

### Step 6: Preventive Improvement

The team notices other services have similar `catch` patterns. They add error-handling guidelines, enable an appropriate rule if supported by the tool, and add an error-state check to the review checklist.

This example shows the feedback loop does not stop at clearing a single warning. Evidence from one finding can lead to changes in code, tests, conventions, and ways to prevent the issue from recurring.

## 12. Checklist for Turning Findings into Action

When handling an issue or abnormal metric, verify:

- [ ] Results belong to the right project, branch, commit, and analysis run.
- [ ] Rule, code location, and New Code scope have been confirmed.
- [ ] The finding has been classified and verified in context.
- [ ] Impact, likelihood, and blast radius have been assessed.
- [ ] Prioritization decision has justification.
- [ ] There is an accountable owner, due date, and linked ticket or PR.
- [ ] Completion criteria are verifiable.
- [ ] Appropriate tests are added or re-run after fixing.
- [ ] The scanner analyzes the new revision and coverage data matches that revision.
- [ ] The issue or metric is verified by a new report.
- [ ] False positive, accepted risk, or deferred decisions have rationale, an owner, and a review milestone.
- [ ] Trends and recurring causes are used to improve the workflow.

## Conclusion

The feedback loop turns continuous inspection results into verifiable improvements. Teams must verify and classify findings, prioritize by risk, assign accountable owners, fix or document justified decisions, and re-run tests and analysis on the new revision. For cases not fixed yet, records must state rationale, mitigations, approver, and review date. By tracking resolution times, reopened issues, false alerts, and metric trends, the team can tune rules, quality profiles, quality gates, and workflows based on evidence rather than merely running tools and collecting reports.
