# Severity and Priority Are Two Different Perspectives

## Learning Objectives

After this lesson, learners can:

1. Explain accurately that Severity and Priority measure two different aspects of a defect.
2. Assess bug impact based on users, data, business flows, security, scope, and recoverability.
3. Assess urgency based on exposure, release timing, commitments, workarounds, dependencies, and delay risk.
4. Apply Severity and Priority scales consistently with rationale and evidence.
5. Use a triage matrix to discuss cases that do not follow a one-to-one relationship between the two levels.
6. Record Severity, Priority, rationale, owner, and review triggers in defect reports.
7. Avoid common mistakes such as automatically assigning highest Priority to every severe bug or lowering Severity simply because a bug has lower priority.

## 1. Why Are Two Separate Perspectives Needed?

A bug may carry very severe consequences yet currently affect no users because the related feature is turned off. Another bug may only misspell a small line of text, yet must be fixed before a demo or before submitting mandatory documents to a regulator. If a team has only a single "bug level" label, these two situations are easily misordered.

**Severity** answers the question: if the bug occurs under relevant conditions, how serious is its impact?

**Priority** answers the question: how soon must the team resolve this bug and where should it sit in the plan?

The two concepts are related but not synonymous:

- Severity focuses on the consequences of the incorrect behavior.
- Priority focuses on urgency and remediation ordering.
- Severity usually stays stable when only the release schedule shifts; Priority can change with timing, exposure, and plans.
- Severity does not by itself decide who must fix what first; Priority does not replace impact assessment.

For example, a bug could expose sensitive data if an endpoint is enabled. That feature is currently disabled by a feature flag in production, so the team may have time to fix it before turning it back on. Potential impact remains very severe, whereas remediation order considers current exposure and the feature rollout schedule.

Conversely, a typo on the homepage has low Severity but may receive high Priority ahead of a committed launch event. It must be fixed early because of business timing, even though the technical consequence is minor.

## 2. Severity

Severity describes how strongly a defect affects product quality or users when triggering conditions occur. It is an assessment of **impact**, not ease of fixing, coding hours, or how loudly the reporter complains.

When assessing Severity, consider:

- **Functionality:** is a critical function lost or returning wrong results?
- **Users:** how many users or user groups can be affected?
- **Data:** is data lost, corrupted, leaked, duplicated, or unrecoverable?
- **Finance and business:** can it cause mischarging, financial loss, transaction disruption, or breached commitments?
- **Security and privacy:** is there privilege escalation, information disclosure, or weakened controls?
- **Reliability:** does the bug cause outages, hangs, unrecoverability, or severe degradation?
- **Recoverability:** can users self-recover, is there a backup, or a safe workaround?
- **Scope:** does the bug affect a narrow case or a core flow widely?

Not every organization uses the exact same formula. Some processes use impact, scope, and likelihood to tier issues. What matters is that internal definitions are clear, consistent, and grounded.

### 2.1. Example Severity Scale

The four-level scale below is a reference example. Teams must map to their organization's official definitions.

| Level | Reference Name | Meaning | Example |
| --- | --- | --- | --- |
| S1 | Critical | Very severe consequences: critical data loss, unauthorized access to sensitive data, widespread outage, or major damage. | Users of one tenant can view private data of another tenant; duplicate payment recording causes widespread double-charging. |
| S2 | High | Core functionality or a significant user group is affected; serious wrong results or unsafe/difficult workaround. | Unable to complete checkout for a popular payment method; system fails to issue tickets after payment confirmation. |
| S3 | Medium | Functionality degraded or a subset of cases affected; acceptable workaround exists and impact is bounded. | Report filter fails for a rare date combination, though data can be exported another way. |
| S4 | Low | Minor impact, mostly cosmetic or convenience; does not corrupt data or block important flows. | Spacing between two icons slightly misaligned on a secondary screen. |

Severity must rely on grounded consequences, not emotions or phrasing in the ticket.

### 2.2. Frequency and Impact Scope

Frequency can alter overall impact assessment, but occurrence count alone should not determine Severity:

- A bug occurring only 1 in 10,000 times can still be very severe if that occurrence leaks data or loses money.
- A bug occurring frequently that only shifts an icon may still have low Severity.
- A bug affecting one major enterprise customer may have significant business impact despite low user count.

Record frequency, scope, and occurrence conditions explicitly so triagers can evaluate fully. If organizational process keeps Probability/Likelihood in a separate field, do not arbitrarily fold it into Severity.

## 3. Priority

Priority determines the urgency and order in which a defect should be resolved relative to other work. It is a work-management decision based on risk and current context.

Factors commonly influencing Priority:

- **Current exposure:** is the bug impacting real users right now, or is the feature turned off?
- **Timing:** is there an upcoming release, event, reporting close, or deadline?
- **Commitments:** are there SLAs, contracts, regulatory requirements, or customer commitments?
- **Workaround:** is there a safe, simple, acceptable way to avoid the bug?
- **Release scope:** does the bug block the release or affect release goals?
- **Dependencies:** does the bug block multiple teams or other work items?
- **Cost of delay:** will consequences grow significantly if we wait longer?
- **Certainty:** is evidence sufficient for urgent action, or is quick triage needed to confirm?

Priority is not a measure of fix difficulty. A hard-to-fix bug is not automatically low Priority; an easy-to-fix bug is not automatically high Priority. Effort and complexity can influence execution plans, but do not replace urgency decisions.

### 3.1. Example Priority Scale

| Level | Reference Name | Handling Guidance |
| --- | --- | --- |
| P1 | Immediate / Urgent | Handle immediately; may require halting release, rolling back, disabling feature, or triggering incident response. |
| P2 | High | Include in the nearest fix or cycle; clear owner and deadline. |
| P3 | Normal | Schedule in backlog or appropriate release; monitor risk. |
| P4 | Low / Deferred | Can be deferred; address when capacity permits or context changes. |

Level names and counts vary across teams. Read the Priority definitions in your organization's workflow before assigning labels.

### 3.2. Priority Can Change Over Time

A bug affecting no users today can become urgent when:

- A feature flag is about to be turned on.
- A release containing the buggy feature is about to deploy.
- A workaround ceases to be available.
- A major customer begins using the feature.
- A contractual or regulatory deadline approaches.
- A dependent bug blocks resolving multiple other bugs.

When context changes, re-evaluate Priority and record the reason. Severity does not need to change if the inherent impact of the bug has not changed.

## 4. Comparing Severity and Priority

| Aspect | Severity | Priority |
| --- | --- | --- |
| Primary question | How serious is the impact? | How soon must it be fixed? |
| Focus | Consequences when the bug occurs | Urgency and work ordering |
| Basis | Wrong behavior, users, data, security, business flows, scope | Exposure, deadlines, releases, workarounds, commitments, dependencies |
| Contributors | Testers, QA, engineering, business, security | Product owner, triage lead, release owner, and stakeholders |
| Stability | Usually changes little if impact is unchanged | Can change when plans or context shift |
| Example | Exposing private data has severe impact | If endpoint is public, fix immediately; if disabled with verified blocks, schedule before enabling |

A useful sanity-check question:

- Ignoring release schedules and plans, how serious are the bug's consequences? That is the Severity question.
- Knowing current releases, users, deadlines, and workarounds, what should this bug be handled ahead of? That is the Priority question.

## 5. Why High Severity Does Not Always Mean Highest Priority

High Severity usually signals a need for fast triage, yet Priority also depends on exposure and risk control.

Example:

**Scenario:** An admin endpoint has a defect allowing access to sensitive data under a misconfiguration condition. In production, the endpoint is currently disabled; a gateway policy blocks the route, confirmed by an independent check.

- Severity may still be S1 or S2 because if the condition occurs, sensitive data can be exposed.
- Priority may be P2 rather than P1 if the blocking control is verified, there is zero current exposure, and enabling the feature is not in the immediate release.
- Before enabling the endpoint, Priority must rise to P1/P2 per policy and release criteria.

This does not mean taking security bugs lightly. Triage must record mitigations, verification evidence, and conditions that trigger a Priority change. If blocks cannot be verified or there are signs of exploitation, handle via emergency security procedures.

## 6. Why Low Severity Can Still Have High Priority

Priority can be high due to timing or commitments, even when the technical consequence is small.

Example:

**Scenario:** A confirmation page displays the wrong program name ahead of a scheduled launch announcement tomorrow morning. Ordering functionality and data are unaffected.

- Severity may be S4 because the bug affects only display text in one area.
- Priority may be P1 or P2 per release schedule because this page will be demoed publicly and committed copy must be accurate.

After the event, Priority may drop if the page is no longer used. Severity remains low because the defect's inherent impact has not changed.

Another example is incorrect legal copy or pricing information right before publication. Although the bug may be a single text field, legal or commercial consequences may make actual Severity higher. Assess real impact rather than assuming all text bugs are S4.

## 7. Severity × Priority Triage Matrix

A matrix helps the team discuss consistently. It is a decision guide, not an automated formula. Each organization must tailor it to release, safety, security, and risk tolerance policies.

| Severity / Priority | P1 — Immediate | P2 — High | P3 — Normal | P4 — Deferred |
| --- | --- | --- | --- | --- |
| **S1 — Critical** | Usually requires immediate action, incident assessment, and release stop/rollback. | Only when verified mitigations exist and current exposure is zero; set mandatory gate before enabling/releasing. | Exception requires explicit approval, controls, and review date. | Very rare; must not be deferred if severe uncontrolled risk remains. |
| **S2 — High** | Urgent handling if core flows, data, or many users are currently impacted. | Common level for serious bugs needing fixes in an upcoming release. | Acceptable when scope is narrow, safe workaround exists, and current release is unblocked. | Only when risk is mitigated or scope is inactive; must record rationale. |
| **S3 — Medium** | May need high priority due to deadlines, commitments, or upcoming business flows. | Needs early fix if affecting customer segments or key operational milestones. | Schedule in backlog by risk. | Can be deferred when workaround exists and impact is small. |
| **S4 — Low** | Can occur when a minor bug blocks an immediate event or commitment. | Prioritize before demos, public content launches, or specific releases. | Handle in normal cycle if valuable. | Can remain in backlog if causing negligible impact. |

### 7.1. How to Use the Matrix

1. Assess Severity from impact and evidence.
2. Assess Priority from exposure, deadlines, and context.
3. Place the defect in the corresponding cell.
4. Check whether the pair makes sense; if it differs from typical expectations, record the rationale.
5. Define actions, owner, deadline, and re-evaluation conditions.

The matrix does not replace decisions by authorized roles. For security, safety, data loss, or legal obligations, apply the organization's specialized procedures where applicable.

## 8. Practical Triage Examples

### 8.1. Cross-Tenant Data Exposure

**Observation:** Tenant B account calls API with Tenant A record ID and receives data.

- Proposed Severity: S1 — violates data boundaries and privacy.
- Proposed Priority: P1 — must block access, assess scope, and resolve immediately.
- Actions: trigger security workflow, preserve logs, assess accessed data, block exploit path, and verify on fixed build.

Do not wait to identify the entire root cause before applying mitigations if exposure remains open.

### 8.2. Unable to Pay via a Popular Payment Method

**Observation:** A popular payment method returns errors for most customers in production; other methods still work.

- Proposed Severity: S2 — a core flow is significantly degraded.
- Proposed Priority: P1 or P2 depending on revenue share, scope, workarounds, and commitments.
- Actions: check error rate, provider status, fallback routing options, and recovery deadline.

If customers have a safe workaround, Priority may differ compared to having no alternative payment method.

### 8.3. Secondary Report Displays Wrong Date Format

**Observation:** An internal report displays month/day instead of day/month for one locale; stored data is unaltered.

- Proposed Severity: S3 or S4 depending on users and risk of misinterpretation.
- Proposed Priority: P3 if another export works; P2 if the report must be sent to customers on closing day.
- Actions: verify locale, impact on data interpretation, and usage deadline.

Do not automatically treat display bugs as low if they can cause users to misread dates or make wrong decisions.

### 8.4. Typo on Upcoming Launch Page

**Observation:** Program name is misspelled on a public page to be used in tomorrow's event.

- Proposed Severity: S4 if it does not distort legal or transactional info.
- Proposed Priority: P1/P2 due to publication deadline.
- Actions: fix before launch time, verify copy on the right device and build.

### 8.5. Bug in an Unenabled Feature

**Observation:** A code branch in an unenabled beta feature can create duplicate records on retry. The production feature flag is off and no users have access yet.

- Proposed Severity: S2 if duplicate data causes major consequences when the branch activates.
- Proposed Priority: P2/P3 depending on beta rollout schedule and certainty of gating.
- Actions: record condition blocking activation before fix, assign owner and re-check milestone.

If the feature flag could be enabled unexpectedly or the route is not locked down, Priority must increase.

## 9. Process for Assessing Severity and Priority in Triage

A triage process should separate impact assessment from remediation ordering decisions.

### Step 1 — Verify the Bug Report

- Confirm the observed behavior.
- Check expected result and requirement source.
- Verify build, environment, data, and steps to reproduce.
- Distinguish product defects from test or environment errors.

### Step 2 — Assess Severity

Answer:

- Which users or data are affected?
- Which business flow is wrong or halted?
- Is data lost, leaked, corrupted, or duplicated?
- Is there a security, safety, or legal violation?
- What is the scope and recoverability?
- Is there a safe workaround?

Record Severity with rationale, e.g., "S2 because most customers cannot complete checkout using the default payment method".

### Step 3 — Assess Priority

Answer:

- Is the bug occurring in production?
- Is there a nearby release or deadline?
- Are specific customers or commitments affected?
- Can a workaround suffice until fixed?
- Does delay increase risk?
- Does the bug block other teams or work?

Record Priority and desired timeline, e.g., "P1 because it blocks customer transactions with no alternative method".

### Step 4 — Consult the Matrix and Discuss Exceptions

If Severity is low yet Priority is high, state the deadline or commitment. If Severity is high yet Priority is not the highest level, state the mitigations, unexposed scope, and conditions requiring escalation.

Do not change one label just to make the two labels look "matched".

### Step 5 — Assign Owner and Actions

Define:

- Responsible person or team.
- Immediate mitigation actions if needed.
- Target build or release.
- Resolution deadline.
- Retest and regression tests required.
- Conditions for raising/lowering Priority or re-evaluating.

### Step 6 — Re-Evaluate When Context Changes

When new data arrives regarding scope, exploitability, workarounds, feature flags, or releases, update the assessment. Keep change history and reasons so readers understand why remediation order shifted.

## 10. Who Decides Severity and Priority?

Specific roles vary by organization, though providing evidence should be separated from decision accountability.

| Role | Typical Contribution |
| --- | --- |
| Tester/QA | Describes failure, provides evidence, proposes initial Severity and test scope. |
| Developer/Tech lead | Assesses affected components, reproducibility, technical scope, and mitigation options. |
| Product owner/Business owner | Assesses business impact, customers, commitments, and priority ordering. |
| Security/Privacy/Safety owner | Assesses specialized risks and mandatory response requirements. |
| Triage lead | Coordinates, applies scales, records decisions, and resolves disagreements. |
| Release owner | Decides release conditions, deferral, rollback, or risk acceptance within authority. |

Testers can propose both levels, but should not assume final decision authority when the workflow assigns approval elsewhere.

## 11. Recording Severity and Priority in Defect Reports

Do not just record labels. Record a rationale brief enough for others to understand the basis.

| Field | Content |
| --- | --- |
| Severity | Level and primary impact: S1/S2/S3/S4 per team scale. |
| Severity rationale | Users, data, functionality, scope, recoverability, and evidence. |
| Priority | Urgency and handling order: P1/P2/P3/P4. |
| Priority rationale | Exposure, deadline, release, workaround, commitments, and delay risk. |
| Owner | Team/person responsible for investigating or fixing. |
| Target | Target release, sprint, or deadline. |
| Mitigation | Feature disablement, rollback, workaround, or temporary control. |
| Review trigger | Condition requiring Severity/Priority re-evaluation. |

### 11.1. Recording Example

**Defect:** VIEWER account can access the admin report API.

- Severity: S1 — unauthorized users receive admin data; risk of cross-tenant data exposure.
- Priority: P1 — endpoint is deployed and reachable; must block access and investigate immediately.
- Owner: API authorization and security triage team.
- Mitigation: apply policy blocking endpoint and verify with an independent test.
- Target: emergency fix per security process.
- Review trigger: if gateway policy is proven to block all access and the endpoint is unexposed, triage may revisit technical ordering while maintaining a no-release condition until fixed.

This is an illustrative example; official levels must follow the organization's scales and workflows.

## 12. Reporting and Coordinating Work After Triage

After triage, turn the assessment into trackable actions:

1. Update Severity and Priority with rationale.
2. Assign an owner and responsible team.
3. Record target deadline or release.
4. Record workaround or mitigation measures.
5. Define gating conditions before release or feature activation.
6. Link related test cases, runs, requirements, and incidents.
7. Define retest and regression scope.
8. Set a review milestone if not handled immediately.

Do not use Priority as an absolute promise of a completion date when the team has not committed. Distinguish priority level, target plan, and approved deadline.

## 13. Common Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| High Severity always equals P1 | Ignores exposure and mitigations | Assess impact and urgency separately. |
| Low Severity always equals P4 | Misses deadlines, commitments, or public copy | Consider timing and consequences of delay. |
| Assigning Severity by fix difficulty | Confuses technical effort with impact | Base Severity on consequences to users and systems. |
| Assigning Priority by whoever complains loudest | Inconsistent decisions | Use evidence, risk, and triage workflow. |
| Lowering Severity because a workaround exists | Can distort inherent impact records | Record workaround in rationale; adjust Severity only if internal definitions permit and impact supports it. |
| Keeping old Priority despite release shifts | Work order no longer fits | Re-evaluate against current schedule and exposure. |
| Not recording rationale for chosen levels | Others cannot review or challenge | Write brief, concrete, evidence-backed rationale. |
| Treating a matrix as an absolute law | Ignores special context | Use matrix as guidance and document exceptions. |
| Putting Severity/Priority in title instead of description | Title fails to state wrong behavior | Use dedicated fields for both levels. |
| Omitting owner and review milestone | Defect sits in backlog with no action | Assign owner, target, and review trigger. |

## 14. Severity and Priority Triage Checklist

### Severity

- [ ] Incorrect behavior and expected result verified.
- [ ] Impact on functionality and users described.
- [ ] Data, financial, security, and privacy risks considered.
- [ ] Scope and occurrence conditions recorded.
- [ ] Recoverability and workarounds described.
- [ ] Severity includes evidence-based rationale.

### Priority

- [ ] Current exposure identified.
- [ ] Releases, deadlines, and commitments considered.
- [ ] Is a workaround safe and available?
- [ ] Risk of delay evaluated.
- [ ] Dependencies and blocked work identified.
- [ ] Priority has owner, target, and rationale.

### Decision and Tracking

- [ ] Severity and Priority recorded as two separate fields.
- [ ] Matrix used as guidance, not mechanical formula.
- [ ] Exceptions have rationale and approver.
- [ ] Mitigations in place if not fixed immediately.
- [ ] Re-evaluation trigger defined when context changes.
- [ ] Retest and regression scope defined.

## 15. Practice Exercises

### Scenario 1 — Security Bug in an Unenabled Feature

An admin endpoint can return sensitive data to the VIEWER role if enabled. In production, the feature flag is off and a gateway policy blocks the endpoint. Release enabling the feature is planned in three weeks.

**Tasks:**

1. Propose Severity.
2. Propose current Priority.
3. State evidence to verify before keeping Priority below the highest emergency tier.
4. Identify conditions that would force Priority to increase.

**Self-check hint:** Severity may be S1/S2 because impact upon unauthorized access is severe. Priority may be P2 if flag disablement and gateway block are independently verified, no alternate route exists, and exposure is zero. Before enabling the feature, a fix and authorization retest are mandatory. If the policy is uncertain, the endpoint is reachable, or release moves up, Priority rises to P1.

### Scenario 2 — Display Bug Before an Event

A program name on a public page has a one-character typo. Transactions and data are unaffected. The page will be presented during tomorrow's announcement event.

**Tasks:** Propose Severity, Priority, and actions.

**Self-check hint:** Severity is typically S4 if purely cosmetic and not distorting legal/pricing info. Priority may be P1/P2 due to announcement deadline. Fix and verify on the right build before the event.

### Scenario 3 — Duplicate Payment

When the provider resends a callback with the same event ID, some transactions record payment twice. The bug reproduced in production for a group of customers.

**Tasks:** Propose Severity, Priority, and mitigation actions.

**Self-check hint:** Severity S1 or S2 depending on scope and damage; Priority typically P1 due to active financial risk. Prevent duplicate impact, reconcile transactions, preserve evidence, apply urgent fix, and verify idempotency/retry after fix.

### Scenario 4 — Internal Report with Wrong Date Format

An internal report displays dates as MM/DD instead of DD/MM. Stored data is accurate; users can switch locale or export CSV. Period-close is one month away.

**Tasks:** Propose Severity, Priority, and review triggers.

**Self-check hint:** Severity S3/S4 depending on misreading risk and users. Priority may be P3 if workaround is safe enough and deadline is distant. Raise Priority if the report starts going to customers or the workaround stops working.

### Scenario 5 — Matrix Triage Practice

Choose a defect in your project or a hypothetical scenario. Write:

- Title describing observed behavior.
- Expected and Actual.
- Severity with rationale.
- Priority with rationale.
- Exposure and workaround.
- Owner, target release, and review trigger.
- Retest and regression scope.

**Self-check hint:** Both levels must have separate justifications. If both Severity and Priority are high, state consequences and urgency. If they differ, clearly state the context causing remediation order not to match impact level. Reviewers should understand why the team chose those levels without guessing.

## Takeaways to Apply

Severity describes a defect's impact; Priority describes urgency and handling order. The two are often correlated, yet do not have a one-to-one mapping. A severe bug can be temporarily controlled and scheduled before exposure occurs; a minor-impact bug may still need urgent fixing due to deadlines or commitments.

In triage, verify behavior and evidence first, evaluate consequences to select Severity, and then consider exposure, timing, workarounds, and delay risk to select Priority. Record rationale, owner, target, and review triggers. The goal is for the team to understand both how dangerous the bug is and when to act, based on a shared risk picture.
