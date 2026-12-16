# Classifying Findings as To Fix, False Positive, or Accepted Risk

Continuous inspection can generate many findings from static code analysis, testing, dependency scans, and quality rules. Each finding is a signal that needs review; it is not automatically a confirmed bug, nor do all findings require the same handling. The team must classify each finding based on evidence to decide whether to fix the issue, mark it as a false positive, or accept the risk within a specific scope and timeframe.

Making the right decision focuses effort on issues with real impact, keeps analysis history trustworthy, and avoids two extremes: fixing every alert without verification or closing alerts just to make the dashboard look clean. A well-handled finding must have a rationale, evidence, an owner, and a status that accurately reflects the decision.

## 1. Three Primary Handling Paths

After verifying that a finding belongs to the right project and revision, the team typically chooses one of three paths:

| Handling Path | When Appropriate | Expected Outcome |
| --- | --- | --- |
| **To fix** | Evidence shows the issue genuinely exists or the risk must be eliminated under policy. | Make code/configuration changes, run tests, and re-analyze to confirm resolution. |
| **False positive** | The rule condition does not actually apply, or the scanner misinterpreted due to missing context that the team can prove. | Document clear evidence showing the finding is not an issue in this case and request confirmation from an authorized reviewer. |
| **Accepted risk / Won't fix** | The finding is real or the risk remains, but the team decides not to fix it temporarily for an evaluated and approved reason. | Record scope, rationale, mitigations, approver, and review date. |

Status names in the UI vary by scanner. Some tools use False Positive, Won't Fix, Accepted, or similar statuses; some also provide Security Hotspot to request review. Distinguish what each status means in the specific product you use rather than treating label names as universal standards.

**Key distinction:** false positive means the finding is incorrect in the inspected context; accepted risk means the issue or risk still exists but is intentionally accepted. Never use false positive to mean "we know there is a problem, but we don't have time to fix it yet."

## 2. Verifying a Finding Before Deciding

Do not decide based solely on title or severity. First, make sure you are looking at the right finding, the right code, and sufficient evidence.

### 2.1. Confirm Source and Revision

Check:

- Project, module, and repository.
- Commit SHA, branch, and associated pull request.
- Analysis ID and scanner run timestamp.
- Rule ID, rule name, issue type, and rule/profile version if available.
- Reported file/line location or dependency path.
- Whether the finding belongs to new code or pre-existing code under the project baseline.

If the finding comes from an older commit, do not assign blame to the current pull request. Conversely, a pre-existing issue can be triggered or have its impact broadened by a new change; inspect the diff and call paths to evaluate.

### 2.2. Read the Detection Conditions

Open the rule description and determine the exact condition that caused the scanner to raise the finding. A rule may be based on syntax, data types, data flow, APIs, configuration, or metric thresholds. Find out:

1. Which behavior does the rule check?
2. Which input conditions or states cause the issue to occur?
3. Did the scanner trace all relevant steps?
4. Is the finding based on direct evidence or is it only a pattern requiring review?
5. Are there known limitations of the rule or language?

For dependency findings, verify the package, ecosystem, resolved version, dependency path, and affected version range. For coverage or complexity findings, check the metric definition and calculation scope.

### 2.3. Inspect the Actual Context

Read the code surrounding the flagged location, callers, deployment configuration, and protective layers. For data-flow findings, trace the source, propagation, validation/sanitization, and sink. For resource-management findings, check all exit branches, exceptions, and cleanup mechanisms. For authorization findings, examine identities, effective permissions, and actual access paths.

If needed, write a small test or perform a controlled reproduction. Failing to reproduce does not automatically prove a false positive; the trigger condition may not have been recreated properly, or the test environment may differ from production.

## 3. When to Choose "To Fix"

Choose "To fix" when evidence shows the rule condition holds true or the risk must be addressed under organizational standards. Signs include:

- You can reproduce the defect or verify an execution path that causes incorrect behavior.
- Untrusted data can reach a sensitive operation without adequate protection.
- A resource can fail to be released on a realistic execution branch.
- An active dependency falls within an affected version range under matching exposure conditions.
- Configuration violates mandatory policy, such as excessive privileges.
- New code increases complexity, duplication, or missing coverage beyond agreed quality gate thresholds.
- The finding falls into a category that must be remediated for security, operational, or compliance requirements.

### 3.1. Prioritizing Fixes

Severity is one input, not the entire prioritization decision. Also consider:

- **Impact:** consequences for users, data, services, or business operations.
- **Exploitability/reachability:** where and under what conditions the issue can be triggered.
- **Exposure:** whether the component is accessible from a network, users, or other systems.
- **Privilege:** what permissions the process or account holds when the issue occurs.
- **Scope:** how many modules, endpoints, packages, or data types are affected.
- **Confidence:** how strong the scanner's evidence is.
- **Fix availability:** whether a confirmed patch, alternative, or mitigation exists.
- **Change risk:** size of the fix and risk of regression.

A high-severity finding with an unreachable call path may require deeper verification; a medium-severity finding on a public endpoint handling sensitive data may warrant higher priority. Decisions must be grounded in policy and system context.

### 3.2. Planning the Fix

A remediation task should specify:

- Finding/rule ID and link to the report.
- Root cause or hypothesis to verify.
- Planned fix action.
- Tests or checks that will prove the change is correct.
- Module scope and owner.
- Dependency, rollout, or rollback risks if any.

Fix the root cause rather than merely making the flagged line disappear. If a single helper or configuration produces multiple findings, evaluate whether fixing it at the common point resolves them, while verifying all affected call paths.

### 3.3. Confirming Remediation

After fixing:

1. Run relevant unit and integration tests.
2. Rebuild using a configuration representative of the CI environment.
3. Re-run the scanner on the new revision.
4. Verify the finding is resolved or no longer detected under the same conditions.
5. Check that no new findings or regressions were introduced in related modules.
6. Record the fix commit and link it to the original finding.

Do not close a finding manually just because you pushed a commit. Resolved status should be backed by fresh analysis results or verification evidence accepted by your workflow.

## 4. When to Choose "False Positive"

A false positive is a finding where the rule condition does not actually hold in the reported context. This can happen when a scanner lacks cross-module visibility, fails to recognize validation in another layer, misresolves a dependency, or applies a generic pattern to a valid case.

Examples:

- The scanner flags potentially null data, but types or contracts in the caller guarantee the value was already checked, and that evidence is verifiable.
- The scanner detects a data path to a sink, but a sink-appropriate safety control is already applied and enforced on every call path.
- The scanner reports a dependency vulnerability, but the revision's lockfile actually uses a patched version due to a stale report or mismatched package metadata.
- The rule does not apply to the framework/API version in use, and official documentation confirms behavior different from the rule's assumption.

### 4.1. Required Evidence

A false positive request should explain:

1. What the rule is reporting.
2. Why that condition does not hold in this specific context.
3. Where the evidence lives: code paths, tests, contracts, configuration, lockfile, or technical documentation.
4. Scope of the conclusion: only this finding, one location, one version, or an entire pattern.
5. Who reviewed it and when it was confirmed.

Example description you can use:

~~~text
Finding: DATA_FLOW_123 at PaymentRepository.java

Reason for proposing false positive:
The value is validated and converted into a valid PaymentId type
in validatePaymentRequest before reaching the query.
All call paths to this method go through that validator.

Evidence:
- Code path: PaymentController -> PaymentService -> validatePaymentRequest
- Test: PaymentRequestValidationTest
- Verified revision: <commit-sha>

Scope:
Only the finding in method executePayment of this revision.
~~~

This is an illustrative template, not evidence for a real system. When submitting an actual request, replace it with real files, tests, revision, and call paths.

### 4.2. Do Not Use "Cannot Reproduce" as the Sole Reason

A finding might fail to reproduce in tests because:

- The test has not created the right input or state.
- The call path only occurs in the deployment environment.
- The scanner detected a conditional path that tests do not exercise.
- The local environment differs from CI or production.
- The issue depends on concurrency, timing, or specific data.

Document what was tried, which conditions remain untested, and remaining limitations. If evidence is insufficient to determine validity, leave the finding in an investigation state or escalate to a subject-matter expert; do not force it into false positive.

### 4.3. Distinguishing False Positives from Unsuitable Rules

If a rule generates many false alerts due to configuration or broad limitations, the issue may lie in the quality profile, parameters, source scope, or framework modeling. Do not submit individual false positives for every finding if the root cause can be fixed at the configuration or rule level.

However, do not disable a broad rule just because a few cases do not apply. Profile changes must be reviewed, tested on representative code, and checked for their impact on other findings.

## 5. When to Choose "Accepted Risk"

Accepting risk means the team understands the issue or risk remains, but decides not to fix it immediately. This is a risk-management decision, not a conclusion that the scanner is wrong.

Valid reasons may include:

- No compatible patch is available yet; upgrading immediately would disrupt the service.
- The component is scheduled for replacement or decommissioning on a specific date.
- The fix requires major architectural changes that need dedicated testing and rollout planning.
- Verified mitigations reduce exposure in the interim.
- The risk is assessed as low within the specific usage scope and accepted by an authorized person.

Reasons like "no time," "it has been on the dashboard for a long time," or "nobody has reported a bug yet" are not sufficient to accept risk without an impact assessment and an accountable owner.

### 5.1. Minimum Requirements for an Accepted Risk Decision

| Component | Content to Record |
| --- | --- |
| Finding | ID, rule/advisory, location or package, and relevant revision. |
| Risk description | What can still happen and the expected consequences. |
| Scope | Affected modules, environments, users, data, and versions. |
| Reason not fixed yet | Assessed technical constraints, compatibility issues, replacement timeline, or cost. |
| Evidence | Code paths, advisories, tests, configuration, and data supporting the assessment. |
| Mitigations | Access restrictions, feature disablement, monitoring, additional checks, or verified workarounds. |
| Approver | Role/person authorized under internal policy. |
| Owner | Team responsible for monitoring the risk and executing follow-up actions. |
| Timeframe | Expiration date or review date. |
| Reopen conditions | Events requiring re-evaluation, such as changes in exposure, advisories, or versions. |

Accepted risk requires an expiration date or review condition. An open-ended exception easily becomes forgotten debt.

### 5.2. Mitigations Must Have Evidence

A mitigation is only valid if it is actually applied in the relevant environment and can be verified. Examples:

- Restricting the affected endpoint or feature from unnecessary users.
- Narrowing permissions of a service account.
- Disabling the vulnerable module while waiting for a patch.
- Adding monitoring or alerting for exploitation conditions.
- Applying vendor-recommended protective configuration.

Do not write "protected by WAF," "behind firewall," or "manually checked" as sufficient mitigation without specifying the rule, scope, and evidence showing it protects the exact path. A mitigation may reduce risk without necessarily eliminating the root cause.

### 5.3. Who Has Authority to Accept?

Approval authority depends on organizational policy. High-impact security findings may require a security lead or risk owner; code quality findings may require a tech lead or module owner. Developers who introduce or discover an issue should not self-approve exceptions for their own changes if policy requires independent review.

A quality gate may allow an accepted state, but scanner support for that status does not replace internal approval workflows.

## 6. Finding Classification Decision Tree

You can use the following flow to guide triage:

~~~text
Finding is generated
      |
      v
Right project, revision, rule, and scope?
      |
      +-- No --> Fix mapping/configuration or re-analyze
      |
      +-- Yes
          |
          v
Does the rule condition hold in context?
          |
          +-- No, with evidence --> Propose False Positive
          |
          +-- Unclear --> Investigate further / request review
          |
          +-- Yes
              |
              v
Must the risk be eliminated under policy or current severity?
              |
              +-- Yes --> To fix, prioritize, and verify
              |
              +-- Cannot fix immediately
                     |
                     v
          Assessment, mitigation, and approval in place?
                     |
                     +-- No --> Do not accept; continue handling/escalate
                     |
                     +-- Yes --> Time-bound Accepted risk
~~~

This is a conceptual decision tree. Specific statuses must match your workflow and the capabilities of your analysis platform.

## 7. Classification Examples in Continuous Inspection

### 7.1. Finding to Fix: Unclosed Resource

The scanner reports a stream is opened, with an exception branch exiting the method before closing it. Review confirms that branch can occur on file-read errors. The team marks it to fix, adopts the language's proper resource-management construct, and adds tests for both success and exception paths. Afterward, they re-run tests and the scanner to confirm the finding is resolved.

### 7.2. False Positive Finding: Already Validated Data

The scanner flags that request data can reach a query. Reviewing the full call graph shows every call path goes through an allowlist-based validator and the data-access layer uses parameter binding. The team checks tests, verifies no call path bypasses the validator, and documents the exact scope. An authorized reviewer confirms the false positive for that specific finding.

If one controller goes through the validator while a background job calls the service directly, marking the entire method as a false positive is overly broad. You must fix the remaining call path or narrow the conclusion scope.

### 7.3. Accepted Risk: Dependency Cannot Be Upgraded Yet

A dependency scanner detects a runtime package in an advisory-affected version range. The fixed version is currently incompatible with the deployed framework. The team verifies the dependency path, affected conditions, and actively used functionality; they then restrict the relevant feature, add monitoring, and schedule a framework upgrade. The risk owner approves an exception until a specific review date.

During the acceptance window, the team monitors advisories and new patches. Once the framework is upgraded, the exception is revisited and the dependency scan must confirm the updated version.

### 7.4. Insufficient Evidence: Security Hotspot

The scanner flags a sensitive API call site as a security hotspot. This finding asks a reviewer to verify usage rather than asserting a confirmed vulnerability. The team inspects inputs, permissions, configuration, and how the API is invoked. If verified safe, they record the review outcome under the tool's hotspot status; if missing controls are found, they create a fix task. Do not label a hotspot as a false positive merely because the scanner requested review.

## 8. Managing Finding Status and Lifecycle

A finding can pass through multiple states. Names vary across platforms, but the workflow should reflect the core stages:

| Stage | Meaning | Evidence to Store |
| --- | --- | --- |
| Open/New | Finding just detected, no decision yet. | Analysis ID, revision, rule, and location. |
| Triaged | Source verified and initial classification done. | Context, severity, confidence, and triager. |
| Confirmed / To fix | Issue confirmed and requires remediation. | Root cause, plan, and owner. |
| False positive requested/reviewed | Proposed or confirmed that the finding does not apply. | Rationale and concrete evidence. |
| Accepted / Won't fix | Risk accepted under conditions. | Scope, mitigations, approval, and review date. |
| Resolved | Fresh analysis confirms the finding is addressed. | Fix commit and scan/test results. |
| Reopened | Finding reappears or prior decision no longer holds. | New revision, changed conditions, and reopen reason. |

Not every tool supports all intermediate states. If a tool only provides Open/Confirmed/Resolved, the team can manage triage and approvals in an issue tracker or internal workflow, linked back to the original finding.

### 8.1. When Should a Finding Be Reopened?

An accepted or false-positive finding may require re-review when:

- Code paths or deployment configuration change.
- Dependencies are upgraded or an advisory updates its affected version range.
- An endpoint becomes public or a feature is re-enabled.
- Mitigations cease to operate.
- The exception period expires.
- Rules or the scanner are updated in ways that alter evidence.

A false positive confirmed for one revision or scope does not automatically carry over to future changes. Re-evaluate whenever inputs or call paths change.

## 9. Recording Decisions for Audit and Handoff

Each decision needs enough detail for someone else to understand why a finding was fixed, marked false positive, or accepted. A triage record can follow this structure:

~~~yaml
finding:
  id: FINDING-123
  project: billing-service
  revision: commit-sha
  rule: example-rule
decision:
  classification: accepted-risk
  rationale: "Cannot upgrade dependency yet due to verified compatibility constraints."
  evidence:
    - "Dependency path in lockfile"
    - "Vendor advisory"
    - "Tests and environment configuration"
  mitigation:
    - "Disable affected feature in impacted environments"
    - "Monitor logs and alerts"
  owner: "team-billing"
  approver: "risk-owner"
  review_by: "2027-01-31"
  reopen_when:
    - "Framework supports patched version"
    - "Feature is re-enabled"
~~~

This is an illustrative data template, not a standard scanner schema. Do not include sensitive information in description fields; reference an appropriate access-controlled system when needed.

During handoff, provide links to the finding, fix ticket, approval decision, tests, and commits. Never write only "discussed with team" or "agreed" without accountable individuals and traceable evidence.

## 10. Impact of Decisions on Quality Gates

Quality gates typically evaluate issues, metrics, or conditions on new code. Finding classification can affect gates in several ways:

- Findings marked to fix may fail the gate until a remediating commit lands.
- Confirmed false positives can be excluded from violation status by the tool according to supported workflows.
- Accepted risks can be recorded as exceptions, but only bypass the gate if policy permits.
- Untriaged findings should not automatically be treated as false positives or accepted risks.
- A gate may still fail on another condition even after one finding is handled.

The team must define which findings qualify for exceptions, who approves them, how long exceptions last, and which statuses count toward the gate. Never toggle statuses merely to bypass required checks without a documented decision.

### 10.1. Distinguishing Gate Results from Analysis Status

A passing CI job, a completed analysis, and a passing quality gate are three distinct states. A scanner may upload results successfully while the server has not finished processing; analysis may complete while the gate fails; the gate may pass while older findings remain open outside the new-code scope.

When reporting status on a pull request, use the gate result for the exact commit and state which conditions failed. If a finding is conditionally accepted, display or link to the approval decision so reviewers understand the exception.

## 11. Common Classification Mistakes

**Closing a finding because it cannot be reproduced:** failure to reproduce may mean the test did not create the right conditions. Gather more evidence before concluding.

**Using false positive for issues you lack time to fix:** this corrupts history and hides risk. Use accepted risk with approval and a deadline if the issue still exists.

**Accepting risk without an owner:** nobody tracks the exception or owns follow-up remediation. Assign an owner and a review date.

**Relying solely on severity:** severity alone does not reflect exposure, reachability, or impact. Evaluate in application context.

**Ignoring revision and baseline:** a finding may belong to an old commit or sit outside the current diff. Confirm the exact revision before assigning responsibility.

**Applying overly broad exceptions:** suppressing an entire rule or directory can hide new findings. Scope exceptions to specific findings and boundaries.

**Omitting evidence:** future reviewers cannot understand the decision. Record relevant code paths, tests, configurations, or advisories.

**Failing to revisit exceptions:** accepted risk can grow more severe as exposure or dependencies change. Set a review date and reopen conditions.

**Treating security hotspots as false positives:** hotspots require evaluation; safe outcomes must be recorded under the appropriate review status.

**Assuming accepted risk means fixed:** the finding still exists and may require mitigations, monitoring, or future remediation.

## 12. Finding Triage Checklist

- [ ] Finding belongs to the right project, commit, branch, and analysis ID.
- [ ] Rule ID, description, scope, and detection conditions have been read.
- [ ] Related code context, call paths, dependency paths, or configurations have been inspected.
- [ ] Confirmed findings are distinguished from hotspots or alerts requiring review.
- [ ] Impact, reachability, exposure, confidence, and remediation feasibility have been evaluated.
- [ ] If to fix, root cause, owner, tests, and verification method are identified.
- [ ] If false positive, evidence proves the rule condition does not apply.
- [ ] If accepted risk, the remaining risk is clearly described.
- [ ] Accepted risk has mitigations, approver, owner, and review date.
- [ ] Exceptions are narrowly scoped and do not mask new findings.
- [ ] Finding status accurately reflects the decision and scanner conventions.
- [ ] Quality gate is re-checked on the exact revision.
- [ ] Commits, tests, reports, and decisions are linked for traceability.

Classifying findings is an engineering decision grounded in evidence and clear accountability. Fix when the issue exists, mark false positive when evidence proves the rule does not apply, and accept risk only when scope, mitigations, approver, and expiration are defined. This workflow keeps continuous inspection trustworthy and turns alerts into trackable action.
