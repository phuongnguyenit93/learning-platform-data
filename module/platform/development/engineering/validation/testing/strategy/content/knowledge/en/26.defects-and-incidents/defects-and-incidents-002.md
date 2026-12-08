# Distinguishing Severity from Fix Priority

In the **VALIDATION_TESTING_STRATEGY** module, when a software defect is found, the team must evaluate two distinct questions: how serious is the defect's impact, and how soon must it be addressed? These two questions are commonly expressed as **severity** and **priority**. Using the two concepts interchangeably can cause the team to misallocate resources, delay urgent issues, or disrupt plans solely because a high-impact defect does not yet require immediate fixing.

**Severity** describes the degree of impact a defect has on functionality, data, users, business operations, security, or quality attributes. **Priority** describes the order and urgency with which the organization needs to address the defect relative to other work, considering release timing, risk, commitments, and resources. Severity primarily answers "if this defect occurs, how bad is the consequence?"; priority answers "when and ahead of what else must we resolve this defect?".

A defect can have high severity without having the highest priority if it occurs rarely, has a safe mitigation, and does not affect the current release. Conversely, a low-severity defect can still have high priority if it appears on the homepage right before a major event, affects many customers, or violates a published commitment. There is no universal rule that high severity always equals high priority; decisions must weigh impact, likelihood, scope, timing, and business context.

This lesson explains how to define both rating scales, gather data for classification, use a severity–priority matrix, run triage, clarify accountability, update decisions as context changes, and report consistently. The goal is to help teams evaluate defects transparently, prioritize the right work, and explain why a defect is handled at a specific time.

## 1. Understanding Severity and Priority

### 1.1. Severity

Severity describes the extent of consequences when a defect occurs under defined conditions. It focuses on the defect's impact rather than directly dictating the fix schedule.

Aspects that can affect severity:

- Is core functionality stopped or behaving incorrectly?
- Is data lost, corrupted, leaked, or damaged?
- Are security, privacy, or access controls impacted?
- Does it disrupt a critical business process?
- How many users, organizations, or transactions are affected?
- Can users proceed via another path?
- Are the consequences reversible or recoverable?
- Are there safety, legal, financial, or reputational risks?

Severity should be evaluated based on verifiable consequences, with clear reproduction conditions and impact scope. A wrong display color usually has low severity; a defect exposing another tenant's data can have very high severity even if it takes only one request to reproduce.

### 1.2. Priority

Priority describes the urgency and scheduling order of fixing a defect within the plan. It focuses on when action is needed and the cost of delay.

Factors that influence priority:

- Is the defect currently affecting live users or operations?
- Does it impact an upcoming release, deployment, or milestone commitment?
- Is there a safe and feasible workaround?
- Is the impact growing rapidly over time?
- Is there an upcoming event, campaign, or deadline?
- Does the defect affect multiple teams or other dependencies?
- Is the fix required before deploying a related change?
- Does the cost of delay outweigh the fix effort or regression risk?
- Is there a legal, contractual, or policy requirement needing immediate compliance?

Priority is a work-management decision, typically made by the Product Owner, release manager, support lead, or an authorized role. Testers provide evidence and risk analysis; they should not unilaterally decide fix schedules without authority.

### 1.3. Direct Comparison

| Aspect | Severity | Priority |
|---|---|---|
| Core question | How serious are the defect's consequences? | How soon does it need to be handled? |
| Focus | Impact and magnitude of harm | Urgency and work order |
| Basis | Functionality, data, users, security, business | Current impact, deadlines, release, workaround, resources |
| Contributors | Tester, developer, support, business, security | Product Owner, release owner, product management, or delegate |
| When it changes | When new evidence about impact or scope emerges | When context, deadlines, workarounds, or plans change |
| Example | Transaction recorded with wrong amount | Must be fixed before end-of-day reconciliation |

Severity and priority are related but not identical. Severity assesses the defect's impact; priority is a handling decision within the organizational context.

### 1.4. Severity Is Not Ease of Fixing

A defect that is hard to reproduce or requires architectural changes may have low severity; a defect fixed with a single configuration line may have very high severity. Fix effort, technical complexity, and severity are separate attributes.

Likewise, priority does not reflect who reported the bug first or who holds a higher title. Defects must be prioritized by agreed-upon impact and goals, not by personal pressure or how often someone follows up.

## 2. Building a Clear Severity Scale

### 2.1. Why a Unified Rating Scale Matters

If everyone interprets "Critical," "Major," or "Minor" differently, the same defect may be classified inconsistently across teams. A severity scale must define impact levels using observable criteria and representative examples.

Level names and counts depend on organizational processes. A four-level scale is often easy to adopt, though not mandatory for every project.

### 2.2. Example Four-Level Severity Scale

| Level | Illustrative Name | Impact Characteristics | Example |
|---|---|---|---|
| S1 | Critical | System or critical function unusable; major data, security, safety, or financial risk; no acceptable mitigation | Cross-tenant data leak; widespread incorrect money transfers; unrecoverable data loss |
| S2 | High | Important function severely impaired; many users or processes affected; limited or costly workaround | Cannot pay via primary method; cannot create orders for a large customer segment |
| S3 | Medium | Partial function misbehaves, but primary task can still complete via another path; limited scope or consequence | Search filter fails under one condition; secondary field fails to save but can be edited via another flow |
| S4 | Low | Minor presentation, content, or UX issue; does not corrupt critical business outcomes | Minor UI spacing offset; typo in non-critical content |

This is an illustrative scale. Organizations must adapt definitions to their product, risk appetite, and compliance requirements. Do not treat examples as rigid rules if real consequences vary by context.

### 2.3. Determining Severity Based on Consequences

When evaluating, ask in sequence:

1. What is the expected behavior and what actually happened?
2. Which function or process is affected?
3. Was data lost, corrupted, duplicated, or exposed?
4. Which users and how many are affected?
5. Is the impact recoverable or reversible?
6. Are there security, safety, financial, or compliance risks?
7. What conditions trigger the defect, and can the consequences expand?

Do not infer severity solely from the reporter's frustration. Verify impact using data, reproduction, logs, support feedback, or business analysis.

### 2.4. Separating Impact Scope from Consequence Magnitude

A defect affecting few users can still be severe if the consequence per user is huge. For example, a defect affecting only users with financial data access that leaks that data can be high severity.

Conversely, a defect affecting many users that only shifts a decorative element may have lower severity, even if priority rises due to broad visibility or timing.

Thus, affected user count is an important factor, but not the only one.

### 2.5. Classifying When Information Is Incomplete

If consequences are not yet determined, do not assume low severity simply for lack of evidence. Record:

- Provisional severity.
- Observed impact so far.
- Unknowns.
- Evidence needed.
- Person responsible for verification.
- Re-evaluation timing.

For signs involving security, data, or safety, escalate immediately through the appropriate specialist channel per organizational policy, even if scope is unclear.

## 3. Building a Priority Scale Fit for the Process

### 3.1. Priority Indicates Handling Timing

Priority is commonly used to order the backlog or specify fixes required before a milestone. A four-level scale can be defined as follows:

| Level | Illustrative Name | Handling Guidance |
|---|---|---|
| P1 | Urgent | Act immediately; may require halting release, mitigating incident, or deploying a hotfix per process |
| P2 | High | Address in the current cycle or nearest release; needs clear plan and owner |
| P3 | Normal | Schedule in the backlog according to capacity and value |
| P4 | Low | Handle when convenient or bundle with related improvements |

Specific timeframes must be defined by the organization. For instance, "P1 within 4 hours" is meaningful only if backed by matching SLAs, on-call coverage, and response workflows. Do not attach arbitrary deadlines to priority labels.

### 3.2. Factors Determining Priority

**Current impact:** is the defect occurring in production or only detected in test environments? How many transactions or users are impacted right now?

**Urgency:** is there an upcoming release milestone, contract deadline, campaign, or business event?

**Workaround:** do users have a safe, clear, and scalable alternative? Does the workaround add risk or operational cost?

**Scope and spread rate:** does it affect one account or all customers? Is the impact escalating over time?

**Dependencies:** does the defect block other teams, pipelines, migrations, or the release train?

**Cost of delay:** if not fixed immediately, could it cause data loss, wrong transactions, SLA breaches, or higher support costs?

**Fixability and regression risk:** a rushed fix may cause more harm if under-verified. High priority may require mitigation first, followed by a thorough fix later.

### 3.3. Priority Is Not Just "Customers Are Complaining"

Customer feedback is a vital signal, but it must be placed in context:

- Actual severity of impact.
- Number of customers experiencing the issue.
- Affected segment or workflow.
- Availability of an alternative.
- Service or contract commitments.
- Reproducibility and evidence.
- Risk of waiting until the next release.

An issue reported by many users may need high priority due to wide scope. However, a security vulnerability with zero customer reports may still demand urgent handling due to potential consequences.

### 3.4. Priority Can Change Over Time

A defect may escalate from P3 to P1 if:

- A feature is rolled out more broadly.
- The defect appears in production.
- A workaround ceases to be viable.
- An event or commitment deadline approaches.
- Impact scope expands.
- New findings reveal data or security risks.
- An upcoming release depends on the broken area.

Conversely, priority may drop if the defect is mitigated, the feature is turned off, the release date shifts, or a safe alternative is confirmed. Decision history must be preserved to explain why priority changed.

## 4. The Severity and Priority Matrix

### 4.1. Two Independent Evaluation Dimensions

A matrix helps teams discuss both attributes together without conflating them. A simple view:

| Severity \ Priority | P1 Urgent | P2 High | P3 Normal | P4 Low |
|---|---|---|---|---|
| S1 Critical | May block release or require immediate incident response | Usable when mitigated with an active control plan | Only with special justification and authorized sign-off | Rare; review classification |
| S2 High | If active impact or imminent milestone | Typically requires prompt handling | Acceptable with clear workaround and plan | Needs explanation for deferral |
| S3 Medium | Possible when visibility or timing is critical | May be needed before a specific milestone | Common in backlog | Can wait if impact is low |
| S4 Low | Possible if minor defect impacts an imminent campaign or commitment | Possible for quick fixes needed before release | Typically appropriate | Typically appropriate |

This matrix does not automatically derive priority from severity. It highlights plausible combinations and the questions that require justification. Any exception—especially S1 with P3/P4—requires documented rationale, mitigations, and risk acceptance.

### 4.2. Example of S1 with Non-P1 Priority

Suppose a critical defect is discovered in an internal tool not yet rolled out to users. It could corrupt data under a specific operation, so severity is rated high. However:

- The feature is disabled behind a feature flag.
- No real data passes through that path.
- Controls prevent accidental activation.
- No release uses the feature for several months.
- Product and engineering owners agreed on a plan to fix it before enabling the feature.

In this context, priority may be lower than immediate emergency, provided the condition not to enable the feature unfixed is documented. If conditions change, priority must be reassessed.

### 4.3. Example of S4 with High Priority

A minor typo appears on the public registration page right before a major enrollment campaign. It breaks no functionality, so severity is low. However, the page is a primary touchpoint, copy was already approved, and the campaign is about to launch. Fixing it may warrant high priority due to timing and reputation.

This does not mean every pre-release UI bug must be P1. Evaluate coverage, visibility, content commitments, and cost of delay.

### 4.4. The Matrix Does Not Replace Judgment

Do not enforce rigid rules like "S1 is always P1" or "S4 is always P4" when the product operates across varied contexts. The matrix is a tool to clarify reasoning. Legal, security, safety, or mandatory policy requirements may impose fix deadlines independent of the normal matrix.

## 5. Gathering Evidence Before Classification

### 5.1. Reproducible Defect Description

A useful defect report needs:

- Symptom-describing title.
- Version, build, and environment.
- Preconditions and data.
- Reproduction steps.
- Expected result.
- Actual result.
- Reproduction frequency.
- Scope of affected users or data.
- Relevant screenshots, videos, requests, responses, logs, or traces.
- Attempted workarounds and their effectiveness.
- Detection timestamp and last confirmed time.

The report must separate observation from hypothesis. "API returns 500 on payment confirmation" is an observation; "database is failing" is a hypothesis until backed by evidence.

### 5.2. Assessing Impact Scope

Determine:

- One user, one tenant, or multiple tenants?
- One browser, device, or configuration, or all platforms?
- One transaction or an entire transaction type?
- One version or multiple active versions?
- Is data already corrupted, or are only new actions blocked?
- Can affected records be identified?

If scope is unknown, state "undetermined" and create an investigation action. Do not assume small scope just because only one report arrived.

### 5.3. Verifying Frequency and Trigger Conditions

Frequency can influence priority and risk assessment. Record:

- Always happens or only intermittently?
- Depends on data, timing, load, or operation sequence?
- Occurs in production?
- Reproducible via a stable test case?
- Appeared after a specific change?
- Error rate over total attempts, if data is available?

Never use low frequency to downgrade severity if each occurrence causes severe consequences. Frequency is a component of likelihood; it does not erase consequence magnitude.

### 5.4. Evaluating Recoverability and Workarounds

A workaround reduces urgency only when genuinely viable:

- Do users know how to apply it?
- Does it work for all affected cases?
- Does it require manual support or special privileges?
- Does it increase the risk of bad data or fraud?
- Does it incur significant cost or violate policy?
- Can it be sustained until the fix is ready?

For example, instructing users to retry may be a safe workaround for a transient load failure. Asking staff to manually enter refund amounts or share data via unencrypted email is not an acceptable workaround.

## 6. Defect Triage Process

### 6.1. What Is Triage?

Triage is the activity of reviewing, classifying, and deciding how to handle new or outstanding defects. Triage must align on:

- Is the defect valid and reproducible?
- What is the severity?
- What is the current priority?
- Are immediate mitigation or incident actions required?
- Who is responsible for handling it?
- When must it be fixed or re-reviewed?
- What confirmation and regression tests are needed?

Triage is more than picking labels in an issue tracker. It is a decision grounded in evidence, risk, and planning.

### 6.2. Suggested Triage Flow

1. **Intake:** check minimum required info and deduplicate.
2. **Verification:** reproduce or confirm credible evidence.
3. **Impact assessment:** functionality, data, users, security, and business.
4. **Assign severity:** per team-defined scale.
5. **Assess urgency:** timing, current scope, workaround, release milestones, and dependencies.
6. **Assign priority:** authorized role sets handling order.
7. **Assignment:** owner, deadline, and next action.
8. **Follow-up:** update when new evidence or context arrives.
9. **Closure:** confirm fix, regression, and resolution evidence.

### 6.3. Who Participates and Who Decides?

Roles vary by organization, but responsibilities should be defined:

| Role | Primary Contribution |
|---|---|
| Tester / QA | Reproduction, impact description, evidence, proposed severity, and test scope |
| Developer | Root cause analysis, technical scope, fix options, and regression risk |
| Product Owner / Business | Business impact, customer impact, workarounds, and priority value |
| Support / Operations | Production data, frequency, affected users, and mitigations |
| Security / Privacy | Security/privacy risk assessment and specialized handling workflows |
| Release owner / Manager | Release milestones, resources, and promotion decisions per authority |

Not every role needs to attend every triage meeting. Security defects go through security channels; minor copy bugs can go through normal backlog grooming. Priority decision makers must be established upfront.

### 6.4. Emergency Triage vs. Regular Triage

- **Emergency triage:** for defects causing severe active impact, security risks, data loss, or service outages. Trigger the incident/escalation process immediately rather than waiting for the next backlog meeting.
- **Regular triage:** reviews new defects, backlog, priority shifts, and release plans.
- **Release triage:** confirms which defects block release and which can be accepted with mitigations and approvers.

Response times and escalation channels should be defined by organizational and service-level standards.

## 7. Severity and Priority in Different Contexts

### 7.1. Defects in Development or Test Environments

A defect found in a test environment does not automatically have low priority. If it indicates a serious flaw that could reach production, address it promptly before deployment.

Conversely, a failure caused only by bad seed data in a test environment may not be a product defect. Distinguish test defects, environment issues, and application defects before assigning severity.

### 7.2. Defects Affecting Production

When a defect already affects production, priority usually increases due to ongoing impact and cost of delay. However, severity must still describe the defect's consequences; priority governs actions like mitigation, hotfix, rollback, or fixing in the next release.

If the defect causes a service disruption, handle it under incident management. Do not wait for complete root cause analysis before executing safe mitigations.

### 7.3. Security and Privacy Defects

Defects involving authentication, authorization, data leaks, or vulnerabilities may require a dedicated triage process. Do not place sensitive details in public tickets. You must:

- Route to approved security/privacy channels.
- Protect evidence and restrict access.
- Determine the scope of potentially affected data or accounts.
- Assess notification or remediation obligations under policy.
- Execute mitigations and track under an accountable owner.

Severity and priority must follow specialist policies; do not downgrade merely because no complaints arrived or exploitation is unconfirmed.

### 7.4. Content and User Experience Defects

Content, UI, or accessibility defects can vary in severity depending on impact. A typo on a secondary page may be low; a mislabeled checkout button or error message preventing task completion can be higher.

Priority depends on reach, timing, alternatives, and journey criticality. Never dismiss all UI defects as cosmetic.

### 7.5. Rare Defects with Major Consequences

A defect occurring only under rare conditions can still have high severity. For example, mishandling very large amounts or a specific retry sequence creating duplicate transactions. Assess trigger likelihood, safeguards, consequences, and detectability.

Priority may depend on whether the trigger can occur in the current release, but the risk must be documented with re-evaluation criteria.

## 8. Practical Examples Distinguishing Severity and Priority

### 8.1. Example 1: Unable to Pay via Primary Method

**Observation:** customers cannot complete card payments; created orders stay pending.

- Proposed severity: S2 or S1 depending on impact level, scope, and availability of alternative methods.
- Proposed priority: P1 if affecting many customers right now with no viable workaround.
- Required evidence: error rate, transaction volume, provider responses, start time, and fallback payment methods.
- Action: trigger incident process if affecting production, consider routing traffic or safely disabling the broken method.

Severity cannot be determined from a single error screenshot; transaction and scope data are needed.

### 8.2. Example 2: Typo on About Page

**Observation:** one word on the About page is misspelled, with no functional impact.

- Proposed severity: S4.
- Proposed priority: P4 under normal conditions.
- Priority may rise if the page is about to feature in a campaign or approved content must ship on time.
- Evidence: URL, screenshot, confirmed correct copy.

Severity remains low even if priority rises due to timing.

### 8.3. Example 3: Cross-Tenant Data Exposure

**Observation:** a user in tenant A can read tenant B's profile by changing the ID in the request.

- Proposed severity: S1 due to violation of data boundaries and access controls.
- Proposed priority: P1, requiring immediate escalation to the security workflow.
- Evidence: protected request/response, test accounts, tenant scope, and relevant logs.
- Action: restrict access, scope impact, and handle via security/privacy process.

Do not wait to confirm how many people viewed the data before mitigating the risk.

### 8.4. Example 4: Misformatted Report in an Uncommon Locale

**Observation:** amounts in a report use the wrong separator for the selected locale; stored values are unaltered.

- Proposed severity: S3 or S2 depending on risk of user misinterpretation and wrong decisions.
- Proposed priority: P2 if the report is used for an upcoming reconciliation period; P3 if accurate export exists and the period is not imminent.
- Evidence: locale, data, display screenshot, internal value, and formatting rules.
- Action: scope affected locales and reports, fix formatter, and run regression.

If the formatting causes amounts to be misread on financial documents, severity may be higher.

### 8.5. Example 5: Unstable Automated Test

**Observation:** an E2E test fails intermittently due to timing, with no evidence of a product bug.

- Severity: do not assign product severity until a defect is confirmed; log as a test/flaky issue.
- Priority: potentially P2 if the test sits in a release gate and frequently blocks the pipeline; lower if non-critical and isolated.
- Evidence: run history, logs, traces, environment conditions, and frequency.
- Action: investigate test cause, quarantine from gate per process if needed, and preserve failure history.

Do not assign product severity simply because a test turns red.

### 8.6. Summary Table of Examples

| Scenario | Illustrative Severity | Possible Priority | Priority Rationale |
|---|---|---|---|
| Cross-tenant data leak | S1 | P1 | Security and data risk requiring immediate action |
| Primary payment disrupted | S1/S2 | P1 | Ongoing impact affecting revenue |
| Typo on About page | S4 | P4 or P2 | Depends on campaign timing |
| Report locale formatting error | S2/S3 | P2/P3 | Depends on reconciliation cycle and misinterpretation risk |
| Flaky test blocking pipeline | Product severity undetermined | P2/P3 | Depends on release blocking and frequency |
| Rare bug in data recovery flow | S1/S2 | P2 or P1 | Depends on trigger likelihood and mitigations |

Table levels are illustrative. Always apply organization-approved scales and product evidence.

## 9. Recording Severity and Priority in Defect Tracking Systems

### 9.1. Recommended Fields

A defect record should capture:

| Field | Purpose |
|---|---|
| Defect ID | Defect identifier |
| Summary | Brief symptom description |
| Environment / Build | Detection conditions |
| Reproduction steps | Steps to reproduce |
| Expected / Actual | Expected and actual results |
| Evidence | Logs, traces, screenshots, requests, or data |
| Impact scope | Affected users, tenants, functions, and data |
| Severity | Consequence level per agreed scale |
| Priority | Current handling order |
| Workaround | Temporary measure and limitations |
| Owner | Accountable person or team |
| Target release / Due date | Planned resolution milestone |
| Status | Defect lifecycle state |
| Decision rationale | Reason for assigning or changing ratings |
| Review trigger | Condition requiring re-evaluation |

Not every tool provides separate severity and priority fields. If a system uses one field, establish conventions so the distinction between impact and urgency is not lost.

### 9.2. Documenting Classification Rationale

Do not enter only S2/P1. Add a sentence explaining why:

> Severity S2 because card checkout is blocked for a subset of transactions; order data is preserved and bank transfer still works. Priority P1 because the bug is impacting production during peak hours with no suitable workaround for card users.

Rationale helps others understand the decision and reassess when new information arrives.

### 9.3. Preserving Change History

When severity or priority changes, record:

- Old and new values.
- Timestamp.
- Who made the change.
- New evidence or context.
- Reason for change.
- Next action.

Do not overwrite history in ways that prevent the team from explaining why a defect was once deemed low and later became urgent, or why priority dropped after a workaround was found.

## 10. Tracking from Triage to Fix Verification

### 10.1. Severity and Priority Do Not Replace Defect Status

A defect may transition through statuses:

~~~mermaid
stateDiagram-v2
    [*] --> New
    New --> Triaged
    Triaged --> Assigned
    Assigned --> InProgress
    InProgress --> Fixed
    Fixed --> ReadyForRetest
    ReadyForRetest --> Verified
    ReadyForRetest --> Reopened
    Reopened --> Assigned
    Verified --> Closed
    Triaged --> Deferred
    Deferred --> Assigned
    Closed --> [*]
~~~

Status names depend on tools and workflows. Severity and priority are classification attributes; status indicates which processing stage the defect is in.

### 10.2. Verifying the Fix

When a developer reports a fix:

- Confirm the exact build or commit containing the fix.
- Reproduce the original case if conditions permit.
- Confirm expected behavior.
- Check related data or side effects.
- Run regression on at-risk areas.
- Check whether workarounds or temporary configs are still needed.
- Save retest evidence.

Never close a defect simply because code was merged or deployed. Verify behavior under appropriate environments and conditions.

### 10.3. Closing, Reopening, or Deferring

- **Closed:** evidence confirms the defect is resolved per criteria.
- **Reopened:** the defect still occurs or recurred.
- **Deferred:** deferral decision has rationale, an accountable owner, and a review milestone.
- **Duplicate:** linked to the original defect without deleting distinct evidence if it shows additional scope.
- **Won't fix / Accepted:** used only per process, recording rationale and authorized approver.

Deferring a defect does not lower its severity. Priority may shift due to planning decisions, but the defect's impact must still be accurately described.

## 11. Backlog Management and Periodic Priority Review

### 11.1. Ordering the Backlog Using Multiple Factors

The backlog should not be sorted by severity alone. Consider:

- Current priority.
- Severity and impact.
- Business value or risk.
- Affected user count and scope.
- Release milestones or deadlines.
- Workaround and maintenance cost.
- Technical dependencies.
- Fix effort and regression risk.
- Defect age and wait time.
- Recurring defects or upward trends.

Fix effort can break ties among defects of equal urgency, but it should never reduce the defect's assessed consequence level.

### 11.2. Reviewing Outstanding Defects

Periodically review:

- Open P1/P2 defects.
- Unscheduled high-severity defects.
- Long-deferred defects.
- Unowned defects.
- Defects with expiring workarounds.
- Defects related to upcoming changes or releases.
- Defects with new reports or growing impact scope.

An old P4 defect does not automatically become P1. Age is a signal to review, not a formula to auto-escalate priority.

### 11.3. Avoiding Severity/Priority for Individual Evaluation

Do not use the count of high-severity bugs fixed by a developer or reported by a tester to evaluate individual performance. Counts and classifications depend on product scope, complexity, detectability, and triage policies.

Metrics should serve system improvement, such as resolution time, reopen rates, production escapes, recurring causes, and wait time by priority.

## 12. Common Mistakes

1. **Equating severity with priority:** assuming critical bugs must always be fixed ahead of everything else.
2. **Assigning severity by fix difficulty:** confusing consequences with technical effort.
3. **Assigning priority by reporter's title:** prioritizing by personal pressure rather than impact.
4. **Using frequency to lower severity:** ignoring catastrophic consequences of rare bugs.
5. **Treating a workaround as zero risk:** failing to verify the workaround's safety and scalability.
6. **Rating without evidence:** omitting assumptions or unknowns.
7. **Using undefined scales:** every team interpreting S1/P1 differently.
8. **Treating every production bug as P1:** failing to distinguish scope and urgency.
9. **Treating all UI bugs as low:** overlooking task-completion or accessibility impacts.
10. **Failing to update priority when context changes:** keeping stale decisions as impact grows.
11. **Omitting classification rationale:** others cannot understand the current handling order.
12. **Using priority to replace status:** failing to track waiting, in-progress, verified, or deferred states.
13. **Closing defects right after code merge:** skipping post-deployment verification.
14. **Using defect counts to rank individuals:** creating incentives to misclassify and destroying transparency.

## 13. Checklist for Distinguishing Severity from Fix Priority

- [ ] Severity and priority are defined separately in the process.
- [ ] Severity scale describes consequences on functionality, data, users, security, and business.
- [ ] Priority scale describes urgency, ordering, and expected response timing.
- [ ] Defect reports include reproduction steps, expected/actual, and evidence.
- [ ] Impact scope, frequency, and trigger conditions are assessed.
- [ ] Recoverability and workarounds are verified.
- [ ] Severity reflects consequences, independent of fix difficulty.
- [ ] Priority reflects context, deadlines, releases, and cost of delay.
- [ ] The severity–priority matrix guides discussion rather than automating decisions.
- [ ] Security, data, or safety defects route through specialist workflows.
- [ ] Authority to set priority and approve exceptions is defined.
- [ ] Classification rationale and change history are preserved.
- [ ] P1/P2, high-severity, and deferred defects are reviewed periodically.
- [ ] Fixes are retested and regression-checked before closure.
- [ ] Conclusions and residual risks are linked to releases or product decisions.

Distinguishing severity from priority helps teams describe a defect's consequences accurately and decide the right timing to fix it. When rating scales are clear, evidence is thorough, decision authority is defined, and changes are recorded, triage becomes more consistent, resources focus on the right risks, and release decisions are better grounded.
