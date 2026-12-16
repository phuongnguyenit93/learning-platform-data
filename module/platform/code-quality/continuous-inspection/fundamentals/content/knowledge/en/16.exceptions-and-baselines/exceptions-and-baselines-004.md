# Accepting Risk Differs from Confirming a Tool False Positive

## 1. Two Decisions with Completely Different Meanings

In continuous inspection, a scanner may generate a finding when it detects a code pattern, dependency, or configuration showing signs of violating a rule. After review, the team must decide how to handle that finding. Two conclusions are frequently confused:

- **False positive:** the finding does not reflect the issue described by the rule in the code and configuration context under review. Evidence shows the rule's condition is not met, or the scanner misunderstood the data flow, framework, or implementation structure.
- **Accepted risk:** the issue or risk is real, or there is sufficient basis to treat it as credible, yet an authorized person decides temporarily or conditionally not to remediate immediately. This decision is based on context, benefit, cost, mitigations, and residual risk level.

The key distinction is that **false positive speaks to the validity of the detection; accepted risk speaks to a management decision regarding an identified risk**.

If a vulnerability truly exists yet the team cannot upgrade the dependency due to compatibility risks, that is not a false positive. If a scanner flags a dangerous data path yet review proves data is already safely controlled via a proper safe API and the rule does not understand an internal wrapper, the finding may be a false positive. The two cases require different evidence, statuses, and approval workflows.

Misclassification has direct consequences. Marking an accepted risk as a false positive can lose track of a real issue. Marking a false positive as an accepted risk can cause the organization to retain an unnecessary warning, creating noise in dashboards and backlogs.

## 2. Understand the Finding Before Choosing a Status

Do not choose false positive or accepted risk based solely on severity or a desire to turn the pipeline green. First, understand where the finding originated and what the scanner is asserting.

Gather the following information:

| Information | Question to answer |
|---|---|
| Finding ID | What is the identifier for tracking across analyses? |
| Rule ID and description | Which bug or risk condition is the rule looking for? |
| Project, branch, commit | Which exact project and code version does the finding belong to? |
| File, location, dependency | Which component or code snippet is affected? |
| Data flow / trace | How did the scanner infer the data path or operation? |
| Severity and confidence | How does the tool rate severity and confidence? |
| Profile and scanner version | Which rules are enabled and which analyzer version produced the finding? |
| Baseline | Is the finding new, existing, or newly surfaced due to a rule change? |
| Environment and configuration | What conditions allow the issue to occur? |
| Remediation guidance | What fix is recommended? |

A finding may already be stale if source code was fixed, dependencies upgraded, or rules/profiles changed. Before classifying, confirm the finding still exists in the latest analysis results and within the right scope.

## 3. False Positive: Tool Mistakenly Flagged in a Specific Context

### 3.1. When Can You Conclude False Positive?

False positive is appropriate when concrete evidence shows the finding does not apply. For example:

- A rule assumes untrusted data reaches an SQL sink, yet the actual path uses parameterized queries and the scanner fails to recognize a safe wrapper.
- A scanner flags a secret, yet the string is verified to be a placeholder unusable for authentication with no corresponding real credential.
- A rule detects a dangerous API, yet in the framework version in use, that API is wrapped by a verified safety mechanism.
- A finding points to a file or code snippet not included in the relevant artifact or execution flow, and analysis policy defines that scope as out of target.
- The scanner misinterprets auto-generated code or a language-specific construct as a violation pattern.

The core requirement is proving **why the finding is wrong within the evaluated scope**. A gut feeling of "doesn't look dangerous", inability of current tests to reproduce it, or low severity is not enough to conclude false positive.

### 3.2. Evidence for a False Positive

Evidence can include:

- Full source and call path showing data is handled safely.
- Tests proving invariants or protective behavior.
- Runtime configuration confirming a condition assumed by the rule cannot occur.
- Framework or API documentation describing a safety contract, combined with actual usage in code.
- Verification that a flagged secret is dummy data with no authentication value and does not appear as a real credential in relevant scope.
- Build/artifact evidence confirming the component identified by the scanner is absent from the shipped product, when that genuinely makes the finding inapplicable under the rule and policy.

Simply writing "false positive" without explanation does not help future reviewers understand why the warning was closed. Save a verifiable rationale and specify the conclusion's scope.

### 3.3. False Positive Is Not an Exemption for Inconvenience

A finding does not become a false positive merely because:

- Fixing the bug is time-consuming.
- No one owns the area.
- The pipeline fails frequently.
- The team does not want to upgrade a dependency.
- Current tests cannot reproduce it.
- The finding has existed for a long time.
- Gate thresholds are too strict.

Those are resource, reproducibility, or policy issues. If the risk is still real, manage it as accepted risk or needs investigation according to evidence.

## 4. Accepted Risk: An Understood Issue Not Addressed Immediately

### 4.1. When Should Risk Be Accepted?

Accepted risk fits when the team understands the issue and an authorized person decides not to remediate immediately. Some situations:

- A dependency has a confirmed vulnerability, yet no compatible version exists to upgrade to.
- Remediation requires major refactoring with disruption risk and is scheduled for an appropriate release window.
- A finding exists in an internal component with limited exposure and verified mitigations in place.
- Immediate remediation could create greater operational risk right now, and deferral is planned.
- A business requirement or technical constraint forces the organization to temporarily retain risky behavior while preparing an alternative.

Accepting risk does not make the finding vanish and does not prove the code is safe. It records that the organization understands the residual risk and has decided to handle it under a specific deadline or condition.

### 4.2. Accepted Risk Requires an Accountable Owner

A risk acceptance decision must be made by an owner or person with authority under organizational policy. The developer who discovers the issue does not necessarily hold authority to accept risk for the entire service or data.

Depending on impact level, the approver may be:

- The application or module owner.
- An engineering lead or service owner.
- A security owner or risk officer.
- A product/risk owner for decisions with business impact.
- Another authorized person defined in internal procedures.

Ticket creators or scanner operators should not self-accept risks beyond their authority.

### 4.3. Accepted Risk Must Have a Deadline or Review Condition

An exception without a review date easily becomes a permanent waiver. An accepted risk record should contain:

- Reason for not remediating immediately.
- Assessed impact and likelihood.
- Accepted scope of systems, versions, or environments.
- Active mitigations.
- Residual risk after mitigation.
- Accountable owner and approver.
- Expiration date or review date.
- Conditions invalidating the decision, e.g., changed exposure, new patch available, or moving to another environment.
- Remediation plan if acceptance is only temporary.

If the organization decides on long-term acceptance, it must still document the basis, approver, and conditions requiring re-evaluation when context changes.

## 5. Comparison Table: False Positive vs. Accepted Risk

| Criterion | False positive | Accepted risk |
|---|---|---|
| Nature | Finding is incorrect or inapplicable in the verified context | Risk is real or sufficiently substantiated to be treated as real |
| Core question | Did the scanner accurately detect an issue? | Does the organization accept the remaining risk? |
| Evidence | Proves rule condition does not exist or is already protected | Demonstrates risk, exposure, impact, and mitigations |
| Decision | Confirms finding does not apply | Authorized person accepts risk |
| Issue state | Not an issue within conclusion scope | Issue still exists or has not been eliminated |
| Remediation plan | Not needed for a verified invalid finding; rule/config tuning may be needed if noisy | Usually has a plan or review condition; long-term exceptions must still be reviewed |
| Time limit | Re-evaluated when code, configuration, or rules change | Requires expiration date or re-evaluation schedule |
| Impact on reports | Can be excluded from valid findings per tool mechanism | Still needs tracking as an accepted risk |
| What invalidates the decision? | Context, code, or evidence changes such that the finding becomes valid | Exposure, impact, mitigations, or policy changes |

Both can be represented by distinct statuses in the tool or ticketing workflow. If the platform supports only one type of suppression, the team still needs to store the decision type and rationale in an appropriate management system.

## 6. Intermediate Statuses Not to Be Confused with the Two Decisions

During triage, other statuses may be needed:

| Status | Meaning | Is it false positive or accepted risk? |
|---|---|---|
| New | Finding was just created | Not yet |
| Needs investigation | Insufficient evidence to conclude | No |
| Confirmed | Evidence confirms the issue exists | Not yet; needs handling decision |
| Fixed, pending verification | Fixed but not yet re-verified | No |
| Verified fixed | Root cause verified as resolved | No |
| Accepted risk | Risk accepted under authority and conditions | Yes, an acceptance decision |
| False positive | Finding proven inapplicable | Yes, a conclusion on finding validity |
| Won't fix | Organization decides not to fix under a specific policy or rationale | Does not automatically mean accepted risk; must record risk and approval |
| Suppressed / ignored | Tool or pipeline stops displaying/blocking the finding | Not a conclusion on validity or risk level |

Status names depend on the tool. Importantly, do not let technical statuses like suppressed or ignored replace management decisions. A finding hidden from a dashboard may still be a real risk.

## 7. Suppression Is a Technical Mechanism, Not Evidence

Suppression can be an annotation in source code, exclusion configuration, rule exception, or action in the scanner UI. It controls whether a finding is displayed or affects a gate.

Suppression by itself does not answer:

- Is the finding valid?
- Has risk been assessed?
- Who approved it?
- Where does the exception apply?
- When must it be reviewed again?

Two cases can exist:

1. **Suppression for false positive:** used to avoid repeated alerts after proving the rule does not apply at a specific location or code pattern.
2. **Suppression for accepted risk:** used to operate under an approved policy while the finding remains a risk to track.

The two cases must be distinguished in metadata or tickets. Do not use the same generic note such as "ignored" for every exception.

### 7.1. Limit Suppression Scope

Limit suppression to the smallest finding, rule, file, or code region supported by the platform. Broad exceptions for an entire module or rule can hide unrelated new findings.

If suppression is placed in source code:

- Write the rationale right next to the required location.
- Reference the ticket or approval decision.
- Use expiration mechanisms if the tool supports them.
- Assign a review owner.
- Inspect the exception when code is moved or refactored.

If suppression is placed in central configuration, retain change history and edit permissions to avoid ownerless exceptions.

## 8. Baselines and Legacy Code Are Not Equivalent to Accepted Risk

A baseline typically defines a reference state or set of findings existing before a milestone. It helps distinguish new issues from historical issues, especially when enforcing quality gates for new code.

A baseline can help:

- Avoid blocking every PR due to all old technical debt.
- Track new findings introduced by current changes.
- Plan remediation of old findings by module and risk level.
- Measure technical debt reduction trends.

Yet a baseline is not a decision that old findings are safe or accepted. A vulnerability existing before the baseline may still require urgent remediation. Being in legacy code only speaks to timing or classification, not validity or risk level.

Keep three concepts separate:

- **Legacy/baseline finding:** issue existing before the reference milestone.
- **Accepted risk:** issue accepted by an authorized person under explicit conditions.
- **False positive:** finding incorrect in the verified context.

An old finding can simultaneously be a confirmed risk awaiting remediation, temporarily accepted, or proven to be a false positive. The baseline does not automatically decide which status applies.

## 9. Decision Workflow

A triage workflow can be organized as follows:

~~~mermaid
flowchart TD
    A[Scanner creates finding] --> B[Identify commit, rule, and scope]
    B --> C[Review source, config, data flow, and evidence]
    C --> D{Sufficient evidence?}
    D -->|Not yet| E[Needs investigation]
    E --> C
    D -->|Yes| F{Does finding apply?}
    F -->|No| G[False positive with evidence]
    F -->|Yes| H[Confirmed risk]
    H --> I{Fixable within deadline?}
    I -->|Yes| J[Assign owner and remediation]
    I -->|Not yet| K[Assess residual risk]
    K --> L{Authority to accept?}
    L -->|No| M[Escalate or continue remediation]
    L -->|Yes| N[Conditional accepted risk]
    J --> O[Fix and re-run tests/scanner]
    O --> P[Verified fixed]
    G --> Q[Narrow suppression if needed]
    N --> R[Track, review, and expire]
~~~

This flow is a reference model. Organizational processes may include additional steps such as security review, risk committee, or release approval.

### 9.1. Do Not Classify Without Sufficient Evidence

If it is unknown whether a dependency is packaged, data flow cannot be determined, or runtime configuration cannot be simulated, keep the status needs investigation. Do not force a finding into false positive just to close a ticket.

### 9.2. Prioritize Remediation for Confirmed Findings

If the issue is real and fixable within an appropriate timeframe, assign an owner and remediation. Do not create accepted risk merely to legitimize not having an assignee yet; if it cannot be fixed right away, a decision and deadline are required.

### 9.3. Accepting Risk Requires Assessing Residual Risk

Residual risk is the risk remaining after mitigations. For example, an endpoint with an access-control finding might be temporarily restricted via network policy, yet you must assess whether that measure truly blocks all relevant access paths.

Do not accept risk merely because a mitigation exists on paper. Evidence is required that the control is active, monitored, and detectable if it ceases to be effective.

## 10. What Does an Accepted Risk Record Need?

An accepted risk record should answer the following questions:

| Field | Information to record |
|---|---|
| Finding reference | Related finding ID, rule, project, commit, or dependency |
| Risk statement | Brief description of what could happen and trigger conditions |
| Evidence | Evidence confirming the issue and impact scope |
| Impact | Data, users, services, or business operations potentially affected |
| Likelihood / exposure | Likelihood, exposure surface, and exploit conditions |
| Existing controls | Controls currently in place |
| Residual risk | Remaining risk after accounting for mitigations |
| Rationale | Why not fixed immediately or why accepted |
| Scope | Applicable environments, versions, modules, and duration |
| Owner | Person responsible for tracking |
| Approver | Authorized approver |
| Expiry / review date | Expiration date or re-evaluation date |
| Remediation plan | Intended action, if the exception is temporary |
| Trigger for reassessment | Events requiring earlier review |

Do not put secrets, tokens, or sensitive data directly inside tickets. Use safe reference IDs and store evidence in authorized systems.

## 11. Example: Real Vulnerability That Cannot Yet Upgrade Dependency

Suppose SCA detects a dependency in a service using a version within the affected range of an advisory. The team verifies the package is in the release artifact and can be invoked through an enabled feature. The vendor has released a fix, yet the new version is incompatible with the current framework.

This is not a false positive because:

- The dependency is genuinely present in the artifact.
- The version falls within the affected range.
- Conditions related to the feature can occur in the deployment environment.
- Evidence comes from the lockfile, SBOM, or artifact and advisory.

The team must:

1. Record the finding as confirmed.
2. Assess exposure, impact, and exploitability in the active configuration.
3. Identify temporary mitigations, such as disabling the affected feature or restricting access paths where appropriate.
4. Verify mitigations actually take effect using tests or configuration checks.
5. Document residual risk, owner, approver, and review date.
6. Plan the framework/dependency upgrade and compatibility testing.
7. Re-scan the artifact after upgrading and verify the finding is resolved.

If an authorized person accepts residual risk while waiting for the upgrade, the proper status is time-bound accepted risk. Do not mark false positive just to remove the vulnerability from reports.

## 12. Example: Scanner Misunderstands a Safe Wrapper

Suppose SAST reports request data passed to a query-execution function. In the project, that function is an internal wrapper that always uses parameter binding and never concatenates user data into SQL syntax.

To verify:

1. Read the finding and data flow to the sink.
2. Open the wrapper implementation and inspect how queries are constructed.
3. Confirm every relevant call path uses parameter binding.
4. Check that no other overload or branch performs string concatenation.
5. Write or inspect tests proving special characters are treated as values.
6. Check whether the scanner has a mechanism to recognize sanitizers or custom safe methods.

If evidence confirms the wrapper protects properly across every call path in scope, the finding can be classified false positive. If the wrapper is only safe for one overload while the finding traverses another overload, risk may still exist. Conclude based on the exact call path, not the function name.

After verifying a false positive, configure the rule to recognize the wrapper or apply a narrow suppression for the finding. Document the rationale so when the wrapper changes, the team can re-evaluate.

## 13. Example: Pre-Baseline Finding That Remains a Risk

A repository established a baseline at the start of the year. During a full scan, the team discovers a security issue in a file-processing module that existed before the baseline. The issue does not appear in the PR new-code gate because it belongs to old code.

This does not make the issue a false positive or accepted risk. The team must:

- Verify the finding still holds on current source.
- Assess whether the module is used and exposed to untrusted data.
- Assign an owner and remediation deadline based on risk level.
- If it cannot be fixed right away, execute the accepted risk process.
- Keep the finding in overall reports and backlog until verified closed.

Baselines only help gates focus on new changes. They are not an exemption mechanism for old issues.

## 14. Exception Expiration and Review

Exceptions should be reviewed whenever any of these events occur:

- A dependency gets a new patch or the advisory changes.
- The module is exposed to the Internet or user base expands.
- Data or privileges handled by the component change.
- Mitigations are removed or no longer verified.
- Source code, wrappers, frameworks, or configurations change.
- A new scanner/rule produces better evidence.
- Expiration or scheduled periodic review arrives.
- A related incident or exploitation indicator occurs.

Upon maturity, the owner must select one of these paths:

1. Remediate and verify closure.
2. Renew with re-evaluation and fresh approval.
3. Narrow exception scope.
4. Switch to an alternative approach or different mitigation.
5. Revoke the exception if risk is no longer acceptable.

Do not auto-renew merely because a ticket remains open. Each renewal must update evidence and confirm the approver still holds authority.

## 15. Impact on Quality Gates and CI

How findings are dispositioned can affect quality gates, yet finding status must be separated from analysis status and gate status.

Principles:

- False positives can be excluded from evaluation if the platform supports the corresponding status or suppression with evidence.
- Accepted risks can be handled via policy-driven gate exceptions, yet the finding still needs tracking in the proper place.
- Gate passed does not prove every finding was resolved.
- Gate failed does not mean the scanner reported falsely; the issue may be confirmed and the gate is enforcing policy correctly.
- Suppression should not automatically erase risk records or approval history.

If the organization allows gate exceptions, specify whether the exception applies to a specific finding, condition, or single release. Avoid creating broad rule exceptions that prevent new findings of the same type from being detected.

CI should store task/analysis reference, commit, gate status, and active exceptions so reviewers know on what basis the result was decided.

## 16. Monitoring Exception Process Quality

Exceptions also need metrics-based management. You can track:

| Metric | Meaning |
|---|---|
| Active accepted risks | Scale of accepted risk |
| Accepted risks by severity and module | Where residual risk concentrates |
| Exceptions expiring soon / overdue | Compliance with review schedules |
| Average age of accepted risks | How long risks persist |
| On-time remediation rate for accepted risks | Effectiveness of remediation plans |
| False positives by rule | Which rules generate excessive noise |
| Re-verified false positive rate | Quality of triage process |
| Suppressions missing owner or rationale | Governance gaps |
| Findings recurring after suppression | Whether exceptions remain appropriate |

Rising accepted risk counts are not necessarily bad if the organization is proactively discovering and recording risks, yet large counts or long lifetimes warrant inspection. High false positive rates may indicate rules, profiles, or framework models need tuning.

Do not set goals to cut exception counts via arbitrary status changes. Metrics must reflect real decisions and evidence.

## 17. Common Mistakes

| Mistake | Consequence | Proper practice |
|---|---|---|
| Marking false positive due to lack of time to fix | Real risks disappear from reports | Confirm finding, then use accepted risk if authorized |
| Accepting risk without recording an owner | Nobody is accountable for tracking | Assign owner and approver |
| Omitting review date | Exceptions become permanent | Record expiry or review schedule |
| Suppressing an entire rule to handle one finding | Hides unrelated new findings | Limit suppression as narrowly as possible |
| Using baselines to ignore old findings | Technical debt and risk are hidden | Track overall findings separately |
| Marking "accepted" without assessing residual risk | Unclear what the organization is accepting | Record impact, exposure, and control measures |
| Treating gate pass as proof of safety | Overlooks risks outside gate conditions | Read findings and exceptions alongside gate results |
| Auto-renewing exceptions | Risk is never re-evaluated | Re-approve based on fresh evidence |
| Writing secret details into tickets | Creates additional credential leak sites | Use safe references, never copy values |

## 18. Checklist for Classifying and Managing Exceptions

### Before Classifying

- [ ] Finding belongs to the exact project, branch, commit, and scanner version.
- [ ] Rule, location, data flow, and relevant configuration have been read.
- [ ] Confirmed finding still exists in current source.
- [ ] Checked baseline and analysis scope.
- [ ] Collected sufficient evidence to conclude or explicitly noted what is missing.

### When Choosing False Positive

- [ ] Evidence shows the rule does not apply in the specific context.
- [ ] Checked all related call paths or configurations.
- [ ] Rationale is clearly documented and verifiable.
- [ ] Suppression is scoped strictly to the finding/scope.
- [ ] Re-evaluation conditions exist when code, config, or rules change.

### When Choosing Accepted Risk

- [ ] Issue or risk has been confirmed.
- [ ] Impact, likelihood, exposure, and residual risk are assessed.
- [ ] Active mitigations exist where appropriate.
- [ ] Owner and properly authorized approver are assigned.
- [ ] Scope, rationale, expiration date, or review date are set.
- [ ] Remediation plan or re-evaluation condition is documented.
- [ ] Finding remains tracked in appropriate reports.

### When Operating CI

- [ ] Exceptions are applied according to exact scope and policy.
- [ ] Gate status and finding status are displayed separately.
- [ ] Baselines are not used to automatically accept risk.
- [ ] Exceptions nearing expiration receive notifications and review.
- [ ] All suppression/profile/gate changes retain history and owners.

## 19. Key Principles to Remember

False positive and accepted risk are two different conclusions. False positive confirms the scanner reported a finding that is invalid or inapplicable in an evidenced context. Accepted risk confirms the organization understands a remaining risk and an authorized person decides to accept it within a defined scope, conditions, and timeframe.

A baseline only distinguishes new code from old code; suppression only controls how a tool processes or displays a finding. Neither mechanism by itself proves an issue is a false positive or that a risk has been accepted.

By classifying accurately, retaining evidence, assigning owners, scoping exceptions tightly, and reviewing on time, teams keep dashboards honest, avoid concealing real risks, and reduce noise from false alerts. This is the foundation for quality gates and continuous inspection to support accountable engineering decisions across every commit, PR, and CI cycle.
