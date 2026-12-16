# Linking Findings to Code Changes and Reviewer Decisions

In a continuous code quality inspection process, a finding is only useful when the team knows where it appeared, which change it relates to, who is accountable for verifying it, and what evidence supports the handling decision. If an analysis report shows an isolated alert disconnected from commits, pull requests (PRs), or review decisions, the team struggles to tell new issues apart from legacy technical debt, risks fixing the wrong location, and cannot easily prove the problem was resolved.

Linking findings to code changes creates a traceability chain from **detection rule → code location → revision → PR/commit → reviewer decision → remediation change → verification result**. This chain helps developers fix the true cause, enables reviewers to make consistent calls, and lets teams track quality across commits, PRs, and CI.

## 1. Findings Must Be Tied to Change Context

A **finding** is an output from an analyzer, test tool, security scanner, or review process indicating a code location or scope that warrants inspection. A finding typically includes a rule ID, message, issue type, severity, file path, and line position.

To reach a decision, add the following context:

- **Project/repository:** which codebase the finding belongs to.
- **Branch and commit SHA:** which revision was analyzed.
- **Pull request:** which change is under review, if the finding arose in a PR.
- **File path and location:** relevant file, line, or code block.
- **Rule ID and analyzer version:** which rule and tool version produced the finding.
- **Baseline/diff:** whether the finding sits in new code, legacy code, or outside the change scope.
- **Handling status:** new, under verification, confirmed, fixed, not applicable, or the platform's equivalent status.
- **Review decision:** who evaluated it, what they concluded, and based on what evidence.

Specific fields vary across platforms. Even if a tool does not store everything in a single record, the team should preserve links or reference IDs to retrieve the needed details.

## 2. Why Link Findings to Commits and PRs?

A finding surfaced during a whole-project scan may have existed for months. Without revision context, recipients may mistakenly assume the current PR introduced it.

Linking to commits and PRs helps:

1. **Identify handling accountability:** know which change introduced the finding or exposed it in a fresh analysis.
2. **Distinguish new from old:** avoid attributing historical findings to the current PR author.
3. **Preserve exact locations:** as code shifts and lines move, reviewers can trace back to the original revision.
4. **Assess relevance:** see whether the finding sits inside the diff or is impacted by the change.
5. **Track remediation:** tie the original finding to the fix commit and post-fix verification run.
6. **Support gate decisions:** identify which findings belong to new code and count toward merge-blocking rules.
7. **Create an audit trail:** know who verified, approved an exception, or accepted risk.

This linkage is not for blaming individuals. The Git author, PR opener, reviewer, and component owner may be different people. The purpose is change traceability and routing work to the right role.

## 3. Determining Whether a Finding Relates to a Change

Not every finding appearing after a commit was caused by that commit. Situations fall into several cases:

| Situation | Interpretation | Handling direction |
|---|---|---|
| Finding on a newly added line | Likely introduced by the current change | Verify logic and trigger conditions; assign author if valid |
| Finding on a modified line | Change may have created or exposed the issue | Compare before/after; inspect behavior and blast radius |
| Finding in unchanged code | Likely pre-existing debt or newly detected by updated rules/analyzers | Do not automatically blame the PR; assess relevance and backlog if needed |
| Finding in another file with a dependency relationship | Current change may indirectly affect behavior | Check call sites, contracts, data, and related tests |
| Finding appeared after upgrading analyzer/profile | Likely a new result from tool or configuration changes | Compare versions, rule sets, baseline, and scan scope |
| Finding matches an existing issue | Likely the same root cause re-reported on another revision | Check fingerprint and link to the managed record |

### Diff Is a Starting Point, Not an Absolute Boundary

A diff locates added, modified, and removed lines. However, a change can affect code outside the diff, for example:

- Changing a function's contract breaks callers elsewhere.
- Changing access permissions or config makes an old code path newly reachable.
- Changing a data schema impacts dependent modules.
- Changing a shared utility alters behavior across many callers.

Thus, a finding outside the diff can still relate to the PR. Reviewers must examine dependency relationships and system behavior rather than checking line coordinates alone.

### Verifying Baseline and Revision

When classifying findings as new vs. old, confirm:

1. The PR's source branch and target branch.
2. The analyzed commit SHA.
3. The merge base or baseline defining new code.
4. Analyzer version and quality profile.
5. Whether the finding already existed in the prior analysis.

If the baseline is wrong, old findings may be misclassified as new or new findings missed. When data is insufficient to determine origin, mark it undetermined and investigate further rather than guessing.

## 4. Identifying Findings Across Analysis Runs

After each commit, line numbers and code positions shift. A finding originally on line 42 can move to line 57 after lines are added earlier in the function. Relying solely on `file + line` causes systems to treat it as a brand-new finding or lose its link to the old one.

Many platforms use fingerprints or matching logic based on rule, content, structure, and relative position to track one finding across runs. Fingerprinting varies by tool and is not always stable across major rewrites or file moves.

Teams should store or be able to retrieve:

- Current finding ID and fingerprint if available.
- Rule ID and original message.
- First-detected revision and most-recent revision.
- Paths, locations, and relevant code snippets at each revision.
- Status before and after each run.
- Links to PRs, issues, or fix commits.

When a finding disappears from a report, do not assume it was fixed. Code may have been excluded from scanning, a rule disabled, a file renamed, the baseline shifted, or the analyzer unable to match it. Confirm why it disappeared before closing.

## 5. Finding Handling Lifecycle

Status names vary by product, yet workflows share logical steps:

1. **Detected/New:** the tool raises a finding on a revision.
2. **Triage/Under review:** an accountable person verifies accuracy, scope, and impact.
3. **Confirmed:** the finding is verified as an issue needing action.
4. **Assigned:** an owner is designated or an issue/PR is linked.
5. **Fixed/Resolved:** a remediation change is implemented.
6. **Verified/Closed:** re-analysis or re-testing confirms the issue is resolved.

Other triage outcomes can include:

- **False positive/Not applicable:** the alert does not apply in the verified context.
- **Accepted risk/Won't fix:** the team decides to accept risk or defer action per policy.
- **Duplicate:** the same issue is already tracked on another record.
- **Needs information:** insufficient data to conclude.

These are domain concepts; not every platform uses identical status names. Map them cleanly to your real workflow and avoid overloading a generic “Closed” status for completely different decisions.

```mermaid
flowchart TD
    A[Finding created on revision] --> B[Triage and inspect diff/baseline]
    B --> C{Sufficient evidence?}
    C -- No --> D[Needs information / investigate further]
    D --> B
    C -- Yes --> E{Conclusion}
    E -- Real issue --> F[Confirmed and assign owner]
    E -- Not applicable --> G[Not applicable with rationale]
    E -- Duplicate finding --> H[Link to primary record]
    E -- Accept risk --> I[Approve time-bound exception]
    F --> J[Fix commit/PR]
    J --> K[CI re-analyzes]
    K --> L{Verified?}
    L -- No --> F
    L -- Yes --> M[Verified / Closed]
    G --> N[Store decision and evidence]
    H --> N
    I --> N
```

## 6. Roles of Developers, Reviewers, and Code Owners

### Developer (Change Author)

- Read the finding and inspect the code snippet, rule ID, and revision.
- Determine whether the finding relates to modified code or indirect impacts.
- Reproduce the issue if possible and provide technical context.
- Fix the root cause, add regression tests, and link the fix commit to the finding/issue.
- Re-run checks on the new revision and share verification results with reviewers.

Authors should not manually close findings merely after editing a line or seeing an alert temporarily vanish. Wait for verification results and respect platform status permissions.

### Reviewer

- Verify the finding is accurately classified with supporting evidence.
- Assess whether the remediation addresses the root cause rather than silencing the alert.
- Check that new tests verify the failure behavior and edge cases.
- Confirm the change preserves contracts and creates no risks for other callers.
- State the decision clearly: request fix, accept, mark not applicable, or request more info.
- Check re-analysis results before approving areas under review responsibility.

### Code Owner

Code owners supply architectural context, history, contracts, and component risk insight. Engage them when a finding affects multiple modules, business policies, or long-term exception decisions.

### Rule Maintainer or Domain Specialist

When a finding shows signs of a rule- or analyzer-driven false positive, the rule maintainer can inspect configuration, versions, and reproducibility. For security issues, code owners may need to collaborate with security specialists to evaluate data flows and controls.

## 7. Recording Reviewer Decisions

A strong review decision lets future readers see:

- Which finding was reviewed.
- Which revision and code location were evaluated.
- Whether the issue relates to the current change.
- What evidence backs the conclusion.
- What action is requested or why no fix is needed.
- Who made the decision and who approved any exception.
- When re-review is required if risk is temporarily accepted.

### Decision Record Template

```yaml
finding_review:
  finding_id: FND-318
  rule_id: possible-null-dereference
  project: order-service
  pull_request: PR-482
  analyzed_commit: 8ac41d2
  classification: confirmed_bug
  relevance: introduced_by_changed_code
  evidence:
    - "Request may omit optional customer field."
    - "Test reproduces failure when customer is missing."
  decision: fix_required
  action:
    - "Add input validation check."
    - "Add regression test for missing customer."
  owner: order-service-team
  reviewer: assigned-reviewer
```

This is an illustrative template, not a mandatory platform schema. Field names, statuses, and approval rules must match your workflow. Never put tokens, personal data, or secrets into review comments; use synthetic or masked data when describing evidence.

### Example of an Actionable Review Comment

A helpful comment can be structured like:

> Finding `FND-318` lies on the branch executed when `customer` is absent from the request. Current tests cover only the populated case. Please confirm expected behavior when this field is missing, add the appropriate check, and add a regression test. Once updated, link the new commit so we can verify the finding is resolved.

The comment identifies location, condition, evidence gap, and next step. It tells the author what to do without personal blame.

## 8. Example: From Finding to Decision and Fix Commit

Suppose an analyzer raises a finding for accessing a property of `customer` without a null check. The finding appears in a PR adding an order-creation endpoint.

### Step 1: Verify Relevance

The reviewer checks the diff and sees the property access was added in this PR. Git metadata ties the finding to the current commit; baseline confirms it is new code. The author verifies `customer` can be missing under the API contract.

### Step 2: Confirm the Issue

The team writes a test simulating a request without the field and observes a runtime error. The finding is classified as a bug, assigned to the PR author, and linked to the corresponding issue or status.

### Step 3: Remediate

The author adds input validation and defines the proper response:

```javascript
function createOrder(request) {
  if (!request.customer) {
    return { ok: false, error: "customer_required" };
  }

  return saveOrder(request.customer, request.items);
}
```

Illustrative code must match your real API contract and error-handling conventions.

### Step 4: Post-Fix Verification

- Unit tests cover both valid requests and missing `customer`.
- Integration tests confirm the endpoint returns the contract-compliant response.
- Analyzer re-runs on the new commit.
- Finding is linked to the fix commit and updated status.
- Reviewer confirms the root cause is handled, tests are meaningful, and no regressions occurred.

Close the finding only when appropriate results exist under project workflow. If the analyzer keeps flagging because it cannot see input validation in another layer, supply evidence or tune the rule through governance instead of deleting the finding silently.

## 9. Handling Pre-Existing Findings, Out-of-Diff Findings, and Non-Applicable Findings

### Pre-Existing Findings

If a finding sits on unchanged code unaffected by the PR, do not automatically block the PR unless the quality gate or project policy requires it. Link it to the technical debt backlog, assign an owner, and prioritize by impact.

If the PR edits a function calling into legacy code or changes execution conditions, an old finding can become relevant again. Reviewers must evaluate behavior, not just line coordinates.

### Out-of-Diff Findings with Indirect Impact

A signature change can break old callers; a configuration edit can expose unreachable legacy code; a schema update can impact other consumers. In these cases, link the finding to the PR via dependency or affected-contract relationships and require appropriate tests.

### False Positive or Not Applicable

When concluding a finding does not apply, the reviewer must record:

- The condition assumed by the rule.
- Real context making that condition impossible or already controlled.
- Evidence such as data flows, tests, configuration, or contracts.
- The verifier and conclusion rationale.

Do not close a finding solely as “cannot reproduce” without knowing how to reproduce or checking the target environment. When information is missing, mark it needing investigation or request further evidence.

### Accepting Risk

When unable to fix yet, a risk-acceptance decision needs an authorized approver, scope, rationale, mitigations, and review deadline. For severe vulnerabilities, follow organizational security governance. A PR comment does not replace formal approval when policy requires a dedicated workflow.

## 10. Linking Findings to Quality Gates and CI

A Quality Gate can use new findings or severity thresholds as merge-blocking rules. To function accurately, the pipeline must know which revision each finding belongs to and how far handling has progressed.

Reference flow:

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI Pipeline
    participant Analyzer as Analyzer
    participant Platform as Quality Platform
    participant Reviewer as Reviewer
    Dev->>CI: Push commit / update PR
    CI->>Analyzer: Analyze revision and diff
    Analyzer-->>CI: Findings and metadata
    CI->>Platform: Submit report tagged with commit SHA
    Platform->>Platform: Link findings, baseline, and PR
    Platform-->>Reviewer: Display new and pre-existing findings
    Reviewer->>Dev: Request fix or record decision
    Dev->>CI: Push fix commit and tests
    CI->>Analyzer: Re-analyze new revision
    Analyzer-->>Platform: New results
    Platform->>Platform: Update finding statuses and gate
    Platform-->>Reviewer: Verification outcome
```

### Integration Principles

- Every report must tag the exact project, branch, PR, and commit SHA.
- Baselines must be defined consistently to separate new from pre-existing findings.
- Findings should display rule ID, location, and revision links.
- CI must never reuse a passing result from an older commit to represent a new HEAD.
- Gates must distinguish new findings, old findings, and approved exceptions.
- When analysis fails or lacks data, never treat disappearing findings as fixed.
- Post-fix results must be saved alongside the fix commit and linked back to the initial finding.

## 11. Tracing When Lines Shift or Findings Disappear

During remediation, line numbers shift, files get renamed, or logic moves into extracted functions. Systems should preserve finding continuity via fingerprints or matching rules, yet reviewers must still verify manually after large structural edits.

A finding may disappear because:

- The root cause was genuinely fixed.
- The code was deleted or moved elsewhere.
- The file fell outside scan scope.
- A rule was disabled or the quality profile changed.
- An analyzer upgrade changed matching behavior.
- A baseline change reclassified the finding.
- An analysis error produced an incomplete report.

Therefore, “no longer appearing” is only a signal. To confirm a fix, inspect the diff, tests, and fresh analysis on the new revision. If code moved, check the new location and equivalent behavior.

## 12. Common Pitfalls

| Pitfall | Consequence | Proper practice |
|---|---|---|
| Blaming every post-CI finding on the PR author | Wrongly attributes old technical debt | Check baseline, diff, and finding history |
| Identifying findings solely by file and line | Loses continuity when lines shift | Use finding ID/fingerprint and revision |
| Closing findings simply because they vanish from dashboards | May miss issues due to rule, scope, or analysis changes | Verify why it disappeared and re-run checks |
| Reviewer only comments “fix this” | Author lacks trigger conditions and impact context | State location, evidence, consequence, and expected action |
| Author disables a rule to pass the gate | Erodes shared controls and hides real defects | Propose rule changes via governance |
| Not linking fix commits to findings | Obscures traceability and resolution-time metrics | Attach fix PR/commit and verification output |
| Granting exceptions with no expiration | Technical debt or risk lingers indefinitely | Record owner, rationale, scope, and review date |
| Checking only findings inside the diff | Misses indirect impact on callers/contracts | Inspect dependencies and affected behavioral scope |

## 13. Checklist for Linking Findings and Review Decisions

- [ ] Finding is linked to the exact project, branch, commit SHA, and PR.
- [ ] Rule ID, analyzer version, file path, and relevant location are present.
- [ ] Baseline and diff are verified before classifying new vs. old findings.
- [ ] Indirect out-of-diff impacts are checked when changing contracts or dependencies.
- [ ] Finding ID/fingerprint tracks continuity across runs if supported by the platform.
- [ ] Reviewer clearly records conclusion, evidence, and next action.
- [ ] Confirmed findings have an owner, remediation PR/issue, and verification criteria.
- [ ] False positives or non-applicable findings carry reviewable rationale and evidence.
- [ ] Risk-acceptance exceptions have an approver, scope, and expiration.
- [ ] Fix commit is linked back to the initial finding.
- [ ] CI re-runs on the new revision and confirms outcomes before closure.
- [ ] Disappearing findings are checked to rule out rule, baseline, or scan-scope changes.

## Conclusion

Linking findings to code changes and review decisions lets the team follow an issue from automated detection through verification and resolution. Git revisions, diffs, baselines, and fingerprints separate new from old findings; authors supply fixes and tests; reviewers verify decision validity; code owners and rule maintainers supply context when needed. When every decision carries evidence, ownership, and links to the fix commit, CI and quality gates reflect the true state of a change while maintaining an audit history for sustained code quality improvement.
