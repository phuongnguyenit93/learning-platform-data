# Handling a False Positive and Recording a Bounded Exception

In continuous inspection, a scanner can generate a finding where, after examining the source and actual context, the team determines the rule alerted erroneously. This is a false positive. Teams must address such findings to avoid wasting triage time and eroding trust in the tooling. However, marking a false positive or adding a suppression can also mask a real issue if the decision rests on guesswork, grants an overly broad exemption, or lacks a review expiration.

A sound workflow starts by verifying the finding, gathering evidence, distinguishing a false positive from other decisions, and then creating a narrow, traceable exception. The exception must specify which finding/rule is exempted, where, on which branch or module, why, who approved it, what mitigations still apply, and when it must be reviewed again. After implementing suppression, the team must re-run analysis to confirm only the approved finding is affected.

This exercise uses a hypothetical scenario: the scanner reports a data path that appears to pass untrusted input into a SQL sink. The developer claims the value is bound via a parameterized query and the alert is a false positive. The task is to verify that claim, document an evidence-backed decision, and create an exception scoped strictly to that finding if the conclusion holds.

## 1. Learning Outcomes

After this exercise, handlers will be able to:

- Identify the exact finding, revision, rule, source location, and analysis.
- Distinguish false positive, not applicable, accepted risk, duplicate, and unresolved.
- Inspect data flow, code context, and rule behavior using evidence.
- Write a rationale clear enough for independent peer review.
- Create an exception record with narrow scope, owner, approver, mitigation, and expiry.
- Translate the decision into a scanner-supported suppression mechanism.
- Verify the suppression does not silence other findings.
- Track exceptions, re-evaluate, and revoke them when conditions change.

The end result is not merely a finding disappearing from the dashboard. It must include an auditable decision, links to evidence, and a bounded exception if genuinely warranted.

## 2. Distinguishing Decisions Before Suppressing

Not every finding a developer prefers not to fix is a false positive. Picking the wrong classification can conceal genuine risk.

| Decision | Meaning | Is an Exception Needed? |
| --- | --- | --- |
| False positive | The finding does not reflect an actual issue given the rule's semantics and current code. | May need suppression so the scanner stops re-reporting the same instance; requires evidence. |
| Not applicable | The rule does not apply to a specific component or context per policy scope. | May need documenting inapplicable scope; must ensure narrow scope. |
| Accepted risk | The issue is real, yet an authorized party accepts it temporarily or conditionally. | Yes; requires owner, rationale, mitigation, approver, and expiry/review date. |
| Duplicate | The finding duplicates an issue already tracked elsewhere. | Usually linked to the canonical issue; do not use suppression to hide independent instances. |
| Won't fix | The team decides not to fix for an evaluated reason. | Not synonymous with false positive; requires policy and proper approval. |
| Needs investigation | Insufficient data to confirm or refute the finding. | Must not be suppressed; continue investigation or follow an approved interim workflow. |

### 2.1. False Positive

False positive means the alert is incorrect in the current code context. For example, a rule detects SQL strings concatenated with `+` without recognizing that the concatenated piece is a table name selected from an immutable allowlist, while user data is bound via a parameterized query. Still, merely claiming "input is validated" is insufficient. Verify the exact data flow and sink.

### 2.2. Accepted Risk

Accepted risk means the finding reflects a real issue, yet the organization accepts the risk via an authorized decision. For example, an internal endpoint accessible only within a restricted network still lacks a control; the team accepts it temporarily while awaiting an architectural change. This is not a false positive.

### 2.3. Not Applicable

Not applicable fits when a rule's applicability conditions do not exist in a specific scope. For instance, a rule checking servlet endpoints is mistakenly applied to a module containing only DTOs and no endpoints. Do not use not applicable to exempt an entire module if endpoints might be added later.

### 2.4. Needs Investigation

If it is unknown whether a framework wrapper parameterizes queries, source-to-sink cannot be traced, or runtime behavior is unverified, keep the status as needs investigation. Never turn missing evidence into a false positive conclusion.

## 3. Practice Scenario

The scanner produces a hypothetical finding with the following details:

~~~text
Project: billing-service
Branch: pull-request/482
Revision: 7c91a4e
Analysis: analysis-2026-12-13-482
Rule: SEC-INPUT-017
Type: SQL injection
Severity: High
File: src/main/java/com/acme/billing/InvoiceRepository.java
Symbol: InvoiceRepository.findByStatus
Line: 86
Issue: ISSUE-4821
Status: Open
~~~

The developer considers the finding a false positive because:

- The status value comes from an internal enum, not an arbitrary request string.
- The value is passed as a bind parameter.
- Column names and sort directions are chosen from a fixed allowlist.
- The scanner fails to recognize the `QueryExecutor.bind(...)` wrapper as a parameterization API.

This is only a hypothesis. The triager must inspect source code, wrapper implementation, call paths, rule behavior, and analysis evidence before deciding.

## 4. Step 1 — Verify the Finding and Data Source

Before reading code, confirm the finding belongs to the right project and revision. A dashboard can display issues from an older branch or incomplete analysis.

Check:

- Project key and repository.
- Branch or pull request.
- Commit SHA.
- Analysis ID and completed status.
- Rule key, rule description, and analyzer version.
- Severity/type and issue status.
- File path, symbol, and line range.
- Fingerprint or native issue key if available.
- Applied profile and rule parameters.

Save links to the finding and raw report. If the analysis is stale or the source scope is wrong, request a re-run before drawing conclusions.

### 4.1. Check Whether the Finding Still Exists

Open the exact revision analyzed by the scanner, not just your current working tree. Confirm the file and symbol exist at that commit. If the developer pushed a fix commit after the analysis, re-run the scan on the new head revision.

### 4.2. Check the Executing Rule

Read the rule description, input assumptions, supported frameworks, and known limitations. Verify the rule key did not change from an analyzer upgrade and parameters hold expected values.

A rule may intentionally alert conservatively when it cannot prove safety across a custom abstraction. In that case, the scanner not understanding a wrapper does not automatically prove a false positive; inspect the wrapper and model configuration.

## 5. Step 2 — Gather Technical Evidence

A false positive decision needs evidence thorough enough for an independent reviewer to verify. Do not rely on a brief claim from the code author or a PR comment.

### 5.1. Trace the Source-to-Sink Flow

For security findings, trace:

1. Source: where does data originate?
2. Transform: how is data parsed, validated, encoded, or type-converted?
3. Control: are there allowlists, authorization checks, or parameter binding?
4. Sink: which sensitive API does data enter?
5. Context: in which transaction, framework, or runtime context is the API called?

For SQL injection, clearly distinguish:

- Query structure: SQL syntax, table/column names, operators, or fragments.
- Query value: data values bound via parameters.

Parameterized queries protect query values when used properly. They do not automatically make concatenated identifiers or SQL fragments safe. Identifiers typically require fixed allowlists or query builder APIs with clear semantics.

### 5.2. Inspect Wrappers and Abstractions

If the project uses a custom wrapper like `QueryExecutor.bind(...)`, inspect the wrapper's implementation:

- Does it genuinely use prepared statements or parameter-binding APIs?
- Do passed values become bind parameters?
- Is there any fallback branch accepting concatenated SQL strings?
- Are there unsafe overloads?
- Is the wrapper used consistently at this call site?

Where possible, write unit/integration tests confirming special input characters are passed as data rather than becoming query syntax.

### 5.3. Inspect Allowlists

If the argument relies on an allowlist, verify:

- Does the allowlist have a finite, controlled set of values?
- Can values be modified by users via config or requests?
- Is there any fallback accepting arbitrary values?
- Is there a safe default on invalid values?
- Do other code branches bypass the allowlist?

A comment saying "this is an internal enum" is insufficient if the enum is constructed from external input or mapped unsafely.

### 5.4. Appropriate Evidence

Attach:

- Links to commit and code lines.
- Wrapper implementation.
- Unit/integration tests.
- Framework API documentation.
- Rule documentation and supported models.
- Reproduction or test case proving input cannot alter query structure.
- Analysis results on the verified revision.

Never place credentials, customer data, or sensitive payloads in exception records. If evidence contains restricted data, store it in an access-controlled system and link to it.

## 6. Step 3 — Formulate a Grounded Conclusion

After gathering evidence, document a clear conclusion and reasoning.

Example false positive conclusion for the hypothetical scenario:

~~~text
Conclusion: False positive for this finding instance.

Evidence:
- The status value is selected from a closed internal enum.
- The value is passed to QueryExecutor.bind(...).
- QueryExecutor uses PreparedStatement parameters for values.
- Dynamic column identifiers are selected from a fixed allowlist.
- No user-controlled string is concatenated into the SQL structure.
- An integration test verifies that special characters remain data.

Limitation:
- The scanner does not model QueryExecutor.bind as a parameter-binding API.
- This conclusion applies only to this call path and current wrapper implementation.
~~~

This conclusion does not claim every call to `QueryExecutor` is safe. It applies strictly to the inspected finding instance and call path. If the wrapper changes, the conclusion must be revisited.

### 6.1. When Evidence Is Insufficient

Mark as Needs investigation, assign an owner and deadline. You can request a security reviewer or framework expert to inspect. Never add a temporary suppression just to turn the pipeline green.

If a release process requires a decision before investigation completes, use the organization's approved emergency risk-acceptance workflow; explicitly record it as a temporary accepted risk, not a false positive.

### 6.2. When the Finding Is a Real Issue

If data flow can be externally controlled, the wrapper has a string-concatenation branch, or the allowlist can be bypassed, the finding is valid. File a remediation task, prioritize by risk, and do not suppress. If remediation must be deferred, use accepted risk with mitigations and expiry.

## 7. Step 4 — Determine Exception Scope

Once a false positive is confirmed, choose the smallest scope sufficient to stop recurring alerts for that exact instance.

Common scope levels, from narrowest to broadest:

1. A single specific finding instance.
2. A specific symbol or method.
3. A specific file.
4. One rule on a narrow path pattern.
5. A module or project.
6. An entire rule/profile across multiple projects.

Prefer the narrowest level supported by the tool. Broader exceptions risk ignoring future code paths.

### 7.1. Scoping by Finding Identity

If the scanner supports suppression by stable issue key/fingerprint, prefer that for triaged finding instances. Check how the tool handles issues after renames/refactors; fingerprint-based suppressions may stop matching if identity changes.

### 7.2. Scoping by File or Path

Use only when the finding instance lacks a suitable suppression key. Paths must be specific with verified patterns. Avoid broad wildcards like `src/main/**` or entire packages if only one method has a false positive.

### 7.3. Scoping by Rule

Do not disable an entire rule over one false positive. If a rule has systematic issues with a framework, require:

- Evidence from multiple representative findings.
- False positive rate analysis.
- Evaluation of true cases the rule is catching.
- Approval from the policy/rule owner.
- Compensating controls and a plan to fix the model.
- Precise module/framework scope and review expiration.

### 7.4. Scoping by Branch

If suppression applies only to a maintenance or release branch, specify the branch pattern and end date. Never assume an exception on a feature branch automatically applies to `main` or other branches.

## 8. Step 5 — Create an Exception Record

An exception record is a structured decision, not merely a "false positive" comment. It must state who decided, why, where it applies, for how long, and what invalidates the decision.

### 8.1. Required Fields

| Field | Contents |
| --- | --- |
| Exception ID | Unique identifier. |
| Finding reference | Issue key, fingerprint, rule, and related analysis. |
| Classification | False positive, not applicable, or accepted risk. |
| Rationale | Specific reasoning; avoid generic descriptions. |
| Evidence | Supporting code, tests, reports, or documentation. |
| Scope | Project, module, branch, path, symbol, or finding instance. |
| Suppression mechanism | How it is implemented in scanner/CI. |
| Owner | Person/team responsible for tracking. |
| Approver | Authorized approver. |
| Mitigation | Remaining controls or risk-reduction measures. |
| Created/approved/effective time | Timestamps for creation, approval, and start of effect. |
| Review/expiry date | Review date and expiration date. |
| Reopen conditions | Conditions requiring re-evaluation of the exception. |
| Status | Draft, pending, approved, active, expired, revoked, or superseded. |

### 8.2. Example Exception Record

~~~yaml
exception:
  id: EXC-2026-0048
  classification: false-positive
  finding:
    project: billing-service
    issue_key: ISSUE-4821
    rule_key: SEC-INPUT-017
    analysis_id: analysis-2026-12-13-482
    revision: 7c91a4e
    file: src/main/java/com/acme/billing/InvoiceRepository.java
    symbol: InvoiceRepository.findByStatus
  rationale:
    summary: >
      This finding instance is a false positive because query values are
      bound through the verified PreparedStatement wrapper and dynamic
      identifiers are selected from a fixed allowlist.
    evidence:
      - commit: 7c91a4e
      - test: InvoiceRepositorySecurityTest
      - wrapper: QueryExecutor.bind
  scope:
    project: billing-service
    branch: main
    path: src/main/java/com/acme/billing/InvoiceRepository.java
    symbol: InvoiceRepository.findByStatus
    finding_instance_only: true
  ownership:
    owner: billing-team
    approver: application-security
  mitigation:
    - "Keep parameter binding for all query values."
    - "Keep dynamic identifiers restricted to the approved enum allowlist."
    - "Retain the integration test for special-character input."
  timing:
    created_at: 2026-12-13T10:00:00Z
    approved_at: 2026-12-13T12:00:00Z
    effective_from: 2026-12-13T13:00:00Z
    review_at: 2027-03-13T00:00:00Z
    expires_at: 2027-03-20T00:00:00Z
  status: active
~~~

This is an illustrative example, not a scanner's default schema. Field names and formats should fit your organization's exception registry. Never record `false-positive` before verification is complete.

### 8.3. Owner and Approver Must Be Explicit

The owner is responsible for tracking the exception, ensuring mitigations remain valid, and reviewing before expiry. The approver is accountable for authorizing the decision under policy authority.

For High/Critical security findings, the requester should not be the sole approver. Enforce separation of duties per internal process. Exceptions for low-severity code smells may follow a lighter process if policy allows.

## 9. Step 6 — Choose Expiry and Re-Evaluation Conditions

Even false positive exceptions require periodic review because code, rules, frameworks, and analyzers evolve. Permanent exceptions easily become stale suppressions.

### 9.1. Distinguishing Review Date from Expiry Date

- Review date: date by which the owner must re-verify evidence and scope.
- Expiry date: timestamp when the exception automatically lapses or stops applying unless renewed.

The review date can precede expiry. For temporary exceptions, include both. For a stable false positive, policy may allow a longer duration while still requiring review if the rule/analyzer or code path changes.

### 9.2. Selecting Duration by Risk and Stability

There is no single duration right for all cases. Consider:

- Rule severity/risk.
- Certainty of evidence.
- Stability of the wrapper/framework.
- How often the code path is modified.
- Whether the scanner supports custom models.
- Ease of detection if safety invariants change.

An exception for a severe security finding needs more frequent review than a low-risk style finding. If a suppression depends on a wrapper implementation, any wrapper change must trigger an immediate review regardless of schedule.

### 9.3. Early Invalidation Conditions

An exception must be re-evaluated when:

- The file or method is refactored/renamed.
- The wrapper or API is modified.
- Rule/analyzer version changes semantics.
- Source scope or project key changes.
- The allowlist expands or switches to dynamic sources.
- Protective tests are deleted or stop running.
- The finding recurs on another code path.
- The owner leaves the team or loses accountability.
- Mitigations are no longer maintained.

Do not wait for expiry if underlying evidence has changed.

## 10. Step 7 — Implement Suppression Safely

Once approved, translate the decision into a scanner-supported mechanism. Exact mechanics depend on the product: issue status, suppression annotations, configuration files, server-side exceptions, or CI filters.

### 10.1. Choosing an Appropriate Mechanism

Prefer mechanisms that:

- Have narrow scope and are reviewable in code/config.
- Bind to finding identity when identity is stable.
- Carry owner, rationale, and expiry or link to the registry.
- Emit audit events.
- Can be checked by automated validation.

If the scanner lacks expiry or owner metadata support, store them in the exception registry and enforce expiration checks in CI/governance workflows.

### 10.2. Avoid Rationale-Free Suppression Comments

An annotation should not simply read:

~~~java
// NOSONAR
~~~

That comment does not show which finding was exempted, who approved it, why, or until when. If inline suppression is mandatory, follow a parseable convention linked to the exception ID, for example:

~~~java
// Suppression: EXC-2026-0048
// Reason: verified parameter binding; review by 2027-03-13
~~~

This example is illustrative only. Use only annotation/comment syntax supported by your scanner and approved by policy. Do not invent custom syntax that causes the tool to skip unintended code.

### 10.3. Verifying Suppression Scope

After applying:

- Confirm the approved finding no longer blocks the gate via the intended mechanism.
- Confirm other findings for the same rule are still detected.
- Confirm suppression does not apply to out-of-scope files/methods/branches.
- Verify generated/test sources and exclusions were not unintentionally affected.
- Record config revision and analysis ID after the change.

Do not declare success merely because finding counts dropped. Prove the target finding is handled properly while the rule still catches other cases.

## 11. Step 8 — Verify with Tests and Analysis

Suppression is only part of the outcome. Confirm the code path remains safe and the tool has not lost detection capability elsewhere.

### 11.1. Testing Behavior

In the hypothetical SQL scenario:

- Verify query values containing special characters remain bound as data.
- Verify identifier values outside the allowlist are rejected.
- Verify fallback branches do not concatenate input strings.
- Verify the wrapper is used across all relevant call sites.
- Verify tests actually run in CI with valid reports.

### 11.2. Testing the Scanner

Prepare equivalent fixtures or code paths:

- Positive case: untrusted input concatenated directly into SQL structure must be detected.
- Negative case: parameterized query via the verified wrapper should not raise the corresponding finding.
- Boundary case: dynamic identifier outside the allowlist must be detected or blocked by validation.

If the scanner does not understand the wrapper yet, the negative case may continue alerting. Evaluate custom modeling or mapping rules rather than broadening suppression to all call sites.

### 11.3. Re-Running Analysis

After configuring suppression:

1. Run the scan on the exact revision.
2. Verify project/branch/commit and analysis ID.
3. Confirm the target finding is handled per the exception.
4. Confirm other findings remain present.
5. Inspect quality gate and import status.
6. Archive reports and config revision as evidence.

If the finding still appears, do not immediately broaden suppression. Check whether fingerprint, path, branch, and suppression mechanism match the current instance.

## 12. Handling Exceptions When Code Changes

Exceptions must not automatically follow new code merely because the file or rule key matches.

### 12.1. Refactoring Within the Same File

If a method is split or merged, line-based suppressions may point to the wrong lines. Review code context and update exception scope. If the finding instance changed materially, create a new finding relation and re-triage.

### 12.2. Renaming or Moving Files

Check SCM history and scanner fingerprint. Migrate the exception only if you prove the code path remains the approved instance and evidence still holds. Record old path/new path and the move commit.

### 12.3. Changing Wrappers or Frameworks

If `QueryExecutor.bind` changes implementation, re-verify parameter binding. Exceptions premised on the old wrapper must pause or undergo review before applying to the new wrapper.

### 12.4. Changing Rules or Analyzers

New rules may check additional conditions absent from old rules. Never automatically carry suppressions over to new rules. Map rules, run fixtures, and re-approve if semantics differ.

## 13. Monitoring and Revoking Exceptions

The exception registry must be reviewed periodically. Active exceptions must retain clear owners, statuses, and review dates.

### 13.1. Exception Dashboard

Monitor:

- Active exceptions by type and severity.
- Exceptions approaching review/expiry.
- Overdue exceptions.
- Exceptions missing owners or approvers.
- Exceptions with unverified mitigations.
- Exceptions tied to upgraded rules/analyzers.
- Findings recurring after suppression.
- Renewal rates and renewal rationale.

### 13.2. Renewing Exceptions

Renewal is a fresh decision, not merely bumping an expiration date. The owner must:

1. Verify the finding remains a false positive or accepted risk remains acceptable.
2. Inspect current code context, rules, and mitigations.
3. Provide updated evidence if changes occurred.
4. Propose a new duration and rationale.
5. Obtain approval commensurate with risk level.
6. Log the renewal event and effective date.

Never auto-renew merely because an exception was not reviewed in time.

### 13.3. Revoking Exceptions

Revoke when:

- The code path no longer satisfies the rationale.
- The finding is confirmed to be a real issue.
- Mitigations were removed.
- The exception expired without renewal.
- Scope is no longer valid.
- A new rule/analyzer resolved the false positive.
- Owner/approver requests termination.

Upon revocation, remove suppression from active configuration per process, re-run analysis, and confirm the rule detects target cases properly. Retain exception history in revoked/expired status; never delete records.

## 14. End-to-End Walkthrough Example

### 14.1. Intake

A developer opens ticket `SEC-4821` for finding `ISSUE-4821`, rule `SEC-INPUT-017`, in `InvoiceRepository.findByStatus`. They request marking it a false positive because the wrapper binds parameters.

### 14.2. Verification

The reviewer checks out exact commit `7c91a4e`, reads the rule description, traces input from the internal enum to the repository method, and inspects `QueryExecutor.bind`. The code uses `PreparedStatement` for values; identifiers come from a constant allowlist. An integration test verifies special characters.

### 14.3. Conclusion

The Application Security reviewer confirms a false positive for this exact finding instance. The conclusion notes the wrapper version and applicability limits, reminding the team that other call sites must be triaged independently.

### 14.4. Exception Approval

The Billing team serves as owner; Application Security serves as approver. The exception is scoped to one project, one branch, one file, one symbol, and one finding instance. The review date precedes expiry. Mitigations require retaining parameter binding, allowlist usage, and integration tests.

### 14.5. Implementation

The platform owner applies suppression by issue identity if supported by the scanner. If only annotations are supported, a convention carrying the exception ID is used and checked by a parser. Config revision is saved in the change record.

### 14.6. Verification

A fresh analysis runs on the same revision. The target finding no longer fails the gate; a positive fixture with SQL concatenation is still detected; other findings under the same rule still appear. Report and test evidence are attached to the exception record.

### 14.7. Monitoring

Prior to the review date, the owner verifies the wrapper and tests remain intact. If the framework or wrapper changes, review occurs early. Once a newer rule understands the wrapper, suppression is revoked and verified not to re-trigger naturally.

## 15. Triage Comment and Decision Template

A triage comment should be concise yet complete:

~~~text
Classification: False positive
Finding: ISSUE-4821
Rule: SEC-INPUT-017
Analysis/revision: analysis-2026-12-13-482 / 7c91a4e

Reason:
The query value is bound through the verified PreparedStatement wrapper.
Dynamic identifiers are selected from a fixed allowlist.

Evidence:
- QueryExecutor.bind implementation
- InvoiceRepositorySecurityTest
- Positive/negative scanner fixture results

Scope:
This finding instance in InvoiceRepository.findByStatus only.

Exception:
EXC-2026-0048
Owner: billing-team
Approver: application-security
Review: 2027-03-13
Expiry: 2027-03-20
~~~

Do not substitute this comment for an exception registry if the organization requires centralized records. Comments should link to the authoritative record.

## 16. Common Pitfalls

**Marking false positive solely because a developer asserts safety:** assertions are not evidence. Inspect data flow, API semantics, and tests.

**Confusing accepted risk with false positive:** real flaws still exist and require risk-owner sign-off. Record the right classification.

**Suppressing an entire rule over one finding:** loses other valid detections. Use narrow scope or fix models/rules if systemic.

**Using broad wildcards:** exceptions may inadvertently cover unreviewed new code. Check patterns and affected file/method counts.

**Missing expiry or review dates:** suppressions persist indefinitely. Assign owners and review schedules.

**No independent approver for severe findings:** decisions lack oversight. Enforce separation of duties per policy.

**Storing only comments without an exception ID:** hard to search and audit. Link to a structured registry.

**Failing to re-check suppressions after refactoring:** fingerprints/paths may shift or suppressions misalign. Review when code context changes.

**Assuming a vanished finding means resolved:** the scanner might have stopped scanning the file or disabled the rule. Verify source scope and positive fixtures.

**Auto-renewing exceptions:** mitigations may be stale. Require review and re-approval.

**Deleting records upon revocation:** destroys decision history. Keep records in revoked/expired status.

## 17. Checklist for Handling a False Positive with a Bounded Exception

- [ ] Finding belongs to the right project, branch, revision, and completed analysis.
- [ ] Rule key, description, parameters, and analyzer version verified.
- [ ] Source location and code context match the finding.
- [ ] Data flow/source-to-sink or rule conditions inspected.
- [ ] Wrapper/framework/allowlist verified from implementation and tests.
- [ ] Concrete evidence documented, not merely developer opinion.
- [ ] Finding accurately classified: false positive, not applicable, accepted risk, duplicate, or needs investigation.
- [ ] Exception scope is as narrow as possible.
- [ ] Exception ID and finding reference recorded.
- [ ] Rationale clearly states reasoning and applicability limits.
- [ ] Owner, approver, and separation of duties are appropriate.
- [ ] Mitigations and protective tests identified.
- [ ] Effective time, review date, and expiry date recorded.
- [ ] Reopen conditions on code/rule/framework changes documented.
- [ ] Suppression uses a scanner-supported mechanism.
- [ ] No disabling entire rules/profiles or broadening paths beyond approval.
- [ ] Post-suppression analysis confirms the target finding is handled.
- [ ] Positive fixtures and other findings under the same rule are still detected.
- [ ] Exception is monitored, renewed, or revoked in a controlled manner.
- [ ] Audit record preserves evidence and status history.

A false positive should be exempted only after verification with evidence and recording a clearly scoped decision. The exception record must retain finding reference, rationale, owner, approver, mitigations, effective time, and expiry. After applying suppression, teams must prove the target finding is properly handled while valid cases continue to be caught. This discipline reduces developer noise while preserving trust in rules, quality profiles, and quality gates.
