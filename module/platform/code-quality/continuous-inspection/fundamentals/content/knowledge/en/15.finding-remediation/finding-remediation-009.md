# Tracking Open, Resolved, and Reopened Statuses by Tool

A finding in Continuous Inspection has its own lifecycle. After a scanner detects an issue, the finding can be triaged, verified, assigned, fixed, closed, or re-detected in a later analysis run. Tracking statuses accurately tells the team what stage an issue is in, who needs to act next, and what evidence permits concluding it is resolved.

Status names and transitions depend on the tool. Some platforms use **Open**, **Confirmed**, **Resolved**, and **Reopened**; others follow different workflows or separate status from resolution (closing outcome/reason). Therefore, you must understand status meanings in the tool you use and distinguish them from resolution, severity, assignee, and the Quality Gate.

## 1. A Finding Has a Lifecycle, Not Just an Alert

During code analysis, a scanner creates findings based on rules and evidence at a specific code revision. Findings must be tracked across multiple analysis runs because code evolves, owners update decisions, and the same issue can reappear.

A high-level lifecycle:

1. **Detected:** a new finding appears in analysis results.
2. **Triaged and classified:** a reviewer verifies whether it requires action or further investigation.
3. **Assigned:** the finding receives an owner, priority, and target deadline.
4. **Remediated or decided:** code is fixed, the finding is verified as a false positive, or risk is accepted per workflow.
5. **Verified and closed:** fresh analysis provides evidence that the finding is resolved or carries a valid resolution.
6. **Reopened if it recurs:** the issue is detected again or the closure decision no longer holds.

Status never replaces evidence. Someone can mark a finding resolved manually, yet without re-analysis or appropriate checks, the team still does not know whether the fix addressed the root cause.

## 2. Common Statuses

The table below describes common meanings of typical statuses. Exact labels and transition rules must be checked against your tool's documentation.

| Status | Common meaning | Appropriate action |
|---|---|---|
| Open | Newly created finding or awaiting action | Review rule, location, evidence, and classify |
| Confirmed | A reviewer verified the finding is a real issue | Assign owner, prioritize, and plan remediation |
| Resolved | Finding reached an ending decision in the workflow | Check resolution and closure evidence |
| Reopened | Finding was previously handled but reappeared or was reopened | Investigate recurrence cause and determine next action |
| Closed | Used by some tools to mark end of the finding lifecycle | Inspect history and closure reason |

Not every tool includes all of these statuses. Some use only Open/Resolved; others have dedicated states for confirmation, assignment, or risk acceptance. Some systems transition statuses automatically after analysis, while others require manual updates.

### Open — Newly Detected or Awaiting Action

Open is typically the initial status when a scanner creates a finding. It shows the issue needs attention, not yet whether it has been confirmed or assigned to a specific owner.

During intake, reviewers should:

- Confirm the finding belongs to the right repository, branch, commit, and analysis run.
- Read the rule, primary location, secondary locations, and trace if available.
- Classify as bug, vulnerability, security hotspot, code smell, or metrics issue.
- Assess severity, likelihood, and confidence.
- Assign an owner or route to the right specialist.

Do not leave findings Open indefinitely. If more evidence is needed, record what information is missing and who is investigating.

### Confirmed — Verified Issue

In workflows with a Confirmed status, it typically indicates a reviewer verified the alert reflects a real issue. It does not mean the issue has been fixed.

For example, a scanner reports request data concatenated directly into SQL. A reviewer reads the dataflow and confirms a feasible path. The finding moves to Confirmed to signal it needs remediation.

After confirming, assign an owner and track the fix. Never treat Confirmed as a completed state.

### Resolved — Ending Decision Reached

Resolved usually means the finding was handled with a specific outcome. That outcome could be fixed, false positive, or a decision not to fix per tool policy.

Always read the accompanying resolution when seeing Resolved. Two findings both in Resolved status can mean very different things:

- One finding is marked Fixed because re-analysis no longer detects the issue.
- One finding is marked False Positive because evidence shows the rule does not apply in that context.
- One finding is marked Won't Fix or equivalent because the team approved not fixing it per policy.

Resolved indicates only that the workflow closed with a reason; it does not by itself prove code was repaired.

### Reopened — Returned to Active Review

Reopened typically indicates a finding was previously handled or closed and now requires renewed attention. This can happen when:

- The bug remains after a fix.
- A later change reintroduces the same issue.
- A protective control was deleted or altered.
- The finding was closed mistakenly or based on incomplete evidence.
- Re-analysis detects the issue again via the tool's tracking mechanism.

Reopened signals investigation, not an automatic judgment that someone fixed it poorly. Inspect commits, traces, rules, and change history to determine why.

## 3. Distinguishing Status, Resolution, and Other Attributes

This distinction is essential when reading a tool's workflow. Fields sit side by side in the UI yet answer different questions.

| Attribute | Question answered | Example |
|---|---|---|
| Status | Which lifecycle stage is the finding in? | Open, Confirmed, Resolved, Reopened |
| Resolution | Why was the finding closed or settled? | Fixed, False Positive, Won't Fix |
| Severity | How severe is the potential consequence? | Critical, High, Medium, Low |
| Confidence | How certain is the detection evidence? | High, Medium, Low |
| Assignee / Owner | Who is accountable next? | A developer or team |
| Tags / Labels | Which category or context does it belong to? | security, legacy, module-orders |
| Due date / SLA | When must it be handled or reviewed? | Target date or policy deadline |

A finding can remain Open while already assigned to an owner. A Confirmed finding may carry high severity while still unfixed. A Resolved finding may have resolution False Positive rather than Fixed.

If a tool merges status and resolution into one field or uses different terminology, map them by actual meaning. Never assume every “Done”, “Closed”, or “Resolved” state means code was fixed.

## 4. Distinguishing Common Resolutions

Some workflows separate closure reasons from status. Common resolutions include:

| Resolution | Meaning | Recommended evidence |
|---|---|---|
| Fixed | Root cause was repaired and the finding is gone in the appropriate check | Fix commit, tests, and re-analysis results |
| False Positive | Rule misfired in the specific code context | Proof of infeasible path or verified controls |
| Won't Fix | Team decided not to fix under approved policy or trade-offs | Rationale, scope, owner/approval, and residual risk |
| Accepted Risk / Risk Accepted | Real risk accepted conditionally if supported by the tool | Approver, mitigations, scope, and review date |
| Deferred | Handling postponed until a later time | Deferral rationale, owner, and due date |

Resolution names are inconsistent across products. Some tools provide Won't Fix without a dedicated Accepted Risk field; teams may need to record risk acceptance in an issue tracker or custom field.

### Fixed Is Not False Positive

- **Fixed:** the issue existed, and the team changed code or configuration to resolve it.
- **False Positive:** the rule condition does not reflect an actual issue in the inspected context.

Do not select False Positive simply because fixing takes time or reproduction is difficult. If risk is real and temporarily accepted, use the appropriate resolution and document the decision.

### Won't Fix Does Not Mean Safe

Won't Fix reflects a decision not to repair. It does not claim the issue does not exist. For security, data, or operational findings, explicitly document residual risk and authorized approval.

## 5. Status Transitions and Conditions to Verify

A conceptual workflow can look like:

~~~mermaid
stateDiagram-v2
    [*] --> Open: Scanner creates finding
    Open --> Confirmed: Confirmed as issue
    Open --> Resolved: False Positive / valid decision
    Confirmed --> Resolved: Fixed and verified
    Resolved --> Reopened: Issue reappears
    Reopened --> Confirmed: Re-confirmed
    Reopened --> Resolved: Remediated or new decision
~~~

This is a conceptual diagram, not a mandatory state machine for every product. Tools may omit Confirmed, auto-mark Resolved after analysis, or define additional states.

Before transitioning status, check:

| Transition | Question to verify |
|---|---|
| Open → Confirmed | Is there evidence the finding is accurate and feasible? |
| Open → Resolved / False Positive | Is there strong proof the rule does not apply in this context? |
| Confirmed → Resolved / Fixed | Did code fix the root cause and did fresh analysis confirm it? |
| Confirmed → Deferred / Won't Fix | Who approved, what is the residual risk, and when is re-review? |
| Resolved → Reopened | Is there new evidence the issue persists or reappeared? |
| Reopened → Confirmed | Have recurrence cause and blast radius been identified? |

Some tools transition status automatically when a scanner no longer detects the finding; others require manual confirmation. Check the tool's issue-matching rules to understand how it tracks old findings across runs.

## 6. When Is a Finding Considered Fixed?

Do not rely solely on an author manually flipping status. A Fixed conclusion requires evidence matching the issue type.

For bugs or vulnerabilities, evidence may include:

- A commit modifying the faulty logic.
- Regression tests reproducing the old condition and verifying new behavior.
- Passing builds and related tests.
- Re-running the scanner on the new commit without detecting the finding.
- Reviewer confirmation that the fix introduces no other risky paths.

For code smells or duplication, evidence may include:

- Refactored code structure matching the goal.
- Tests confirming behavior stayed intact.
- Metrics recalculated over the same scope.
- Reviewer confirmation of improved readability and maintainability.

For configuration findings, evidence may include updated configuration, narrowed permissions, and fresh checks confirming the desired state.

Not every finding is automatically marked Fixed as soon as it disappears. Some platforms require main-branch analysis, issue synchronization, or explicit confirmation. Understand your tool's mechanics before concluding.

## 7. Why Can a Finding Reopen?

Reopening can happen due to an incomplete fix, a new change, or tool tracking behavior. Distinguish these cases:

### Fix Addressed Only Symptoms

For instance, one branch adds a null check while another caller can still pass null into the same sink. On the next run, the scanner detects the alternate path and re-flags it.

### New Change Reintroduces the Issue

A subsequent pull request may re-add unsafe code or bypass validation. Depending on matching capability, the old finding may reopen or a new finding may be created.

### Protective Control Was Altered

A helper previously used to validate or encode data gets modified, replaced, or omitted on some call paths. Findings relying on that helper can reappear.

### Finding Closed Before Verification

Someone may mark Resolved based on an unmerged change or without re-running analysis. Once the scanner runs on the post-merge branch, the issue persists and the finding reopens.

### Tool Updated Rules or Analysis Logic

A new scanner, plugin, rule profile, or configuration version may detect issues unreported previously. This may appear as a new finding, a reopened old finding, or an updated result depending on the product.

Do not assume every Reopened event means the prior fix was sloppy. Compare finding ID, rule, location, trace, commit, and analyzer version.

## 8. Distinguishing Reopened from a New Finding

Both can look similar yet require different tracking:

| Criterion | Reopened | New finding |
|---|---|---|
| History | Has a corresponding finding previously handled or closed | No prior corresponding finding in tracking |
| Possible cause | Old issue persisted or recurred | New change created a distinct problem |
| ID | May retain old ID if the tool correlates the same issue | Usually gets a new identifier |
| Investigation | Review prior fix and status history | Analyze the change introducing the finding |
| Reporting | Can count toward reopen rate | Counts toward new findings per reporting definition |

Not every tool keeps the same ID when a finding reappears. Matching may rely on rule, component, location, hash, or other tracking data. When IDs change, compare rule, snippet, trace, and history to determine whether the root cause is the same.

## 9. Tracking Status Across Multiple Branches and Pull Requests

A finding can appear on feature branches, the main branch, and release branches. Status per branch may differ because code and baselines differ.

Example:

1. Finding is created on a feature branch and linked to a PR.
2. Author fixes code, pushes a new commit, and PR analysis no longer reports it.
3. PR merges into main.
4. Main branch analysis re-runs and confirms the finding is gone.
5. An older release branch without the fix may still retain the finding.

Therefore, when reading status, identify the exact project, branch, PR, and commit. “Resolved on feature branch” does not mean the issue is resolved across every deployed branch.

### Distinguishing Branch-Specific Status from Project-Wide Status

Some platforms track issues separately per branch; others synchronize statuses across branches or expose one primary issue view. Before reporting status, confirm:

- Which branch the finding belongs to.
- Which commit produced the latest analysis on that branch.
- Whether the fix merged into the target branch.
- Whether supported release branches received the fix.
- Whether the tool syncs status/resolution across branches.

## 10. Integrating Finding Lifecycle with Pull Requests and Quality Gates

A Quality Gate can control new finding counts or metric thresholds. However, gates and status workflows serve different roles:

- **Quality Gate:** evaluates whether analysis output meets acceptance criteria.
- **Finding workflow:** tracks each issue as open, confirmed, handled, or reopened.
- **Triage:** decides who handles it, priority, and resolution rationale.

For example, a PR may fail the gate due to a new Critical vulnerability. The author fixes the code and re-runs analysis; the finding disappears and the gate passes. If a later change reintroduces the same flaw, the finding may reopen or be created anew, and the new change's gate may fail again.

Verify how your tool treats False Positive, Won't Fix, and Accepted Risk in metrics and Quality Gates. Some resolutions exclude findings from certain counts; that does not mean actual risk vanished. Organizational policy must define permitted exceptions and approval authority.

## 11. Retaining History and Evidence for Every Status Transition

Every important decision should be traceable. A useful audit record captures:

| Field | Content |
|---|---|
| Finding ID / Rule ID | Finding and rule identifiers |
| Repository / Branch / Commit | Location of the analysis result |
| Before and after Status | Status transition |
| Resolution | Closure reason if applicable |
| Actor | Person who updated or approved |
| Timestamp | Date and time of transition |
| Evidence | Trace, test, commit, scanner output, or triage rationale |
| Owner | Next accountable person |
| Due date / Review date | Remediation deadline or re-review date |

History answers key questions: who closed the finding, on what evidence, which commit fixed it, and why it reappeared.

If the tool offers an audit log, issue activity feed, or history, use it as the source of record. Never store only current status, as it erases prior decisions.

## 12. Monitoring Finding Handling Health

Beyond open finding counts, teams can track operational metrics:

| Metric | Meaning | How to use it |
|---|---|---|
| Open findings | Number of unhandled or unresolved findings | Gauge backlog size |
| Finding age | How long findings have stayed open | Spot neglected issues |
| Time to triage | Time from detection to initial decision | Assess intake speed |
| Time to resolve | Time from detection/confirmation to team-defined closure | Assess remediation throughput |
| Reopen rate | Ratio of closed findings later reopened | Spot incomplete fixes or weak verification |
| False-positive rate | Ratio of findings verified as false alerts | Tune rules, profiles, and configuration |
| Accepted-risk aging | Duration accepted risks remain unresolved | Prompt re-evaluation of mitigations and decisions |
| SLA breach | Findings exceeding priority deadlines | Identify bottlenecks and overdue risk |

Define denominators, start/end timestamps, and formulas clearly for each metric. For example, time to resolve can start at creation or confirmation; both yield different numbers.

Do not use reopen rate to blame individuals. A high rate may indicate insufficient tests, rule changes, premature closures, or systemic patterns regenerating the issue. The goal is improving verification and fix quality.

## 13. Lifecycle Example from Open to Reopened

Suppose a scanner detects request data concatenated into SQL in an order-lookup endpoint.

| Time | Event | Illustrative status | Evidence |
|---|---|---|---|
| T1 | Scanner detects source-to-sink path | Open | Finding ID, rule, trace, and commit |
| T2 | Reviewer confirms feasible path | Confirmed | Trace review and endpoint inspection |
| T3 | Author switches to prepared statements | In progress | Fix commit and tests |
| T4 | CI re-runs; finding disappears | Resolved / Fixed | New analysis result and passing tests |
| T5 | Another PR reintroduces concatenated SQL | Reopened or new finding | New trace, new commit, and issue history |

At T5, the team compares finding IDs and traces to tell whether the tool reopened the old issue or created a new one. Either way, the recurrence cause must be addressed; if unsafe patterns are copied in multiple places, consider better abstractions, rules, or review checklists.

## 14. Common Mistakes in Status Management

| Mistake | Consequence | Fix |
|---|---|---|
| Treating Confirmed as fixed | Issue remains live while mistaken for done | Separate confirmation from resolution |
| Assuming Resolved always means Fixed | False Positive or Won't Fix gets misread as repaired code | Check resolution and evidence |
| Closing findings manually before re-analysis | Unknown whether the fix addressed the root cause | Re-run scanner on the right commit |
| Marking hard-to-fix issues False Positive | Corrupts reports and statistics | Use deferred or accepted-risk status per policy |
| Ignoring Reopened findings | Issue may exist in release branches | Inspect commits, traces, and prior fixes |
| Not separating Reopened from new findings | Skews metrics and traceability | Check ID, rule, component, location, and history |
| Not tracking by branch | Fix on one branch is assumed everywhere | Confirm status per critical branch |
| Omitting transition rationale | Future reviewers cannot understand old decisions | Record evidence, owner, resolution, and timestamp |

## 15. Finding Lifecycle Tracking Checklist

- [ ] Finding is confirmed under the right repository, branch, commit, and analysis run.
- [ ] Status meanings are understood for the specific tool in use.
- [ ] Status is distinguished from Resolution, Severity, Confidence, and Owner.
- [ ] Open findings have an intake assignee or investigation plan.
- [ ] Confirmed findings have an owner, priority, and next action.
- [ ] Resolved findings carry a resolution and matching evidence.
- [ ] Fixed items are verified by tests and re-analysis where applicable.
- [ ] False Positives carry specific rationale and evidence.
- [ ] Won't Fix or Accepted Risk items have approval, mitigations, and review date.
- [ ] Reopened findings are investigated across commits, traces, and prior history.
- [ ] Reopened findings are distinguished from new findings.
- [ ] Branch and PR statuses are interpreted in the right scope.
- [ ] Status transition history is traceable.
- [ ] Metrics for finding age, resolution time, and reopen rate use consistent definitions.

## Conclusion

Tracking findings requires understanding lifecycles and status semantics in each tool. Open typically marks a newly detected issue; Confirmed indicates the issue is verified; Resolved shows the workflow closed with a resolution; Reopened signals renewed review because the issue persisted or reappeared.

Distinguishing Status from Resolution prevents confusing fixed code, false positives, and decisions not to fix. When every transition carries an owner, history, and proper evidence, teams can track findings across commits, pull requests, and branches, catch recurring problems early, and drive remediation improvements with trustworthy data.
