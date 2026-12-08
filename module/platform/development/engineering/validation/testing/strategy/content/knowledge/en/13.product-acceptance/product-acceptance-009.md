# Recording Conditional Acceptance and Remaining Actions

In a project, test results are not always completely passing or completely failing. The product may meet most criteria while still leaving a low-impact defect, an unverified scope, an operational limitation, or an action to complete post-release. In such cases, parties may consider **conditional acceptance** if residual risks are understood, control measures exist, and authorized personnel approve.

Conditional acceptance is a decision with clear scope and time limits. It records that the product or part of it is permitted to proceed under specific conditions, while remaining actions must still be tracked and completed. This is not a way to flip failing test results to passing, nor does it mean all risks have been eliminated.

## 1. What Is Conditional Acceptance?

Product acceptance is the decision by responsible parties that a product, release, or functional scope meets agreed criteria for handover, release, or operational use. The decision must rely on requirements, test results, risks, known limitations, and operational readiness.

**Conditional acceptance** is an acceptance decision accompanied by conditions, restrictions, or required actions. Examples:

- Allowing a feature release to internal users while finishing compatibility tests on a less common browser.
- Allowing phased rollout with traffic limits while the team monitors performance under higher load.
- Accepting a low-impact UI defect in a release, provided a user support workaround and a specific fix deadline exist.
- Allowing temporary use of a manual operational procedure for a short period, with an owner and date to replace it with an automated solution.

Conditions must be verifiable and enforceable. Phrases like "will fix soon" or "needs further monitoring" are not specific enough to manage. A good condition states the action, accountable owner, due date, closure evidence, and consequence if uncompleted.

Conditional acceptance is typically appropriate when:

- Most objectives and acceptance criteria have passing evidence.
- Remaining items have been identified and specifically described.
- Residual risk falls within thresholds acceptable to the authorized person.
- Appropriate mitigations, scope restrictions, or recovery options exist.
- Follow-up actions have owners, deadlines, and completion criteria.

If evidence is missing for a critical requirement, defect impact is not yet understood, or no one is accountable for accepting risk, the decision should remain pending or rejected until sufficient information exists.

## 2. Distinguishing Test Results and Acceptance Decisions

Test results are evidence of behavior under executed conditions. An acceptance decision is the authorized person's judgment based on all evidence and release context. The two are related yet not identical.

| Concept | Question Answered | Example |
| --- | --- | --- |
| Acceptance criteria | Which conditions must be met for the business to view it as suitable? | Users can pay and receive a valid transaction ID |
| Acceptance testing | Does the product meet criteria in chosen situations? | Execute payment journey with defined data and environment |
| Test results | What happened during execution? | 24 cases passed, 1 case failed, 2 cases blocked |
| Residual risk | What could still go wrong and what is the consequence? | A refund flow through the provider has not been tested on the new sandbox |
| Acceptance decision | Is handover or release allowed, and within what scope? | Conditional acceptance for 10% traffic, with monitoring and review deadline |

A test suite with a high pass rate does not automatically lead to acceptance. A single defect can cause severe consequences; conversely, a minor discrepancy may be acceptable if impact is low, controls exist, and mandatory conditions are not violated.

Do not alter test reports to make the acceptance decision look more favorable. Preserve actual results and record the decision, conditions, and rationale in a separate record or release decision section.

## 3. Categorizing Conditions, Deviations, and Residual Risks

Before deciding, the team should categorize incomplete items. Not all open items carry the same meaning.

- **Confirmed defects:** actual behavior differs from requirements or expected results. Record severity, impact scope, and reproduction evidence.
- **Untested scope:** no evidence exists for a specific platform, integration, data type, or condition. This is uncertainty, not a pass.
- **Environment limitations:** test environment cannot fully simulate production, e.g., load, provider, or network configuration.
- **Open operational actions:** documentation, alerts, runbooks, training, permissions, or support processes are incomplete.
- **Approved deviations:** a requirement or criterion intentionally adjusted and approved by the proper authority.
- **External dependencies:** outcome still depends on a vendor, approval, data, or unready system.

Distinguish issue **severity** from resolution **priority**. Severity describes impact if the issue occurs; priority describes handling order given resources and deadlines. A low-severity bug may still get high priority if it affects an upcoming event; a severe bug must not be downgraded merely because it is hard to fix.

For each open item, determine whether it is a known defect, evidence gap, operational condition, or requirement change. Categorization helps choose the right handling and avoids labeling every problem as "low risk."

## 4. Identifying Residual Risk Before Acceptance

Residual risk is the risk remaining after preventive, detective, or mitigating controls have been applied. The team needs to assess at least:

1. **Possible event:** what could go wrong or remains unverified?
2. **Likelihood:** what data, defect history, or conditions indicate likelihood of occurrence?
3. **Impact severity:** which users, data, funds, operations, reputation, or obligations are affected?
4. **Detectability:** does the system have logs, metrics, alerts, or processes to detect promptly?
5. **Recoverability:** can we roll back, undo, reconcile, restore data, or disable the feature?
6. **Uncertainty:** what is unknown due to missing data or unrepresentative environments?

A likelihood-and-impact matrix can rank risks, yet scores only support discussion. For severe risks, record assumptions clearly and do not let average scores mask an extraordinarily high consequence.

For example, a wrong status label bug may have little impact if underlying data and transactions remain accurate, whereas a bug recording payment twice can cause financial harm and must be fixed before release. Do not merge these two issues into an unexplained composite score.

### Questions Before Proposing Acceptance

- Which users could be affected and to what extent?
- Could the impact happen immediately or only under rare conditions?
- Can we restrict users, features, regions, or traffic to reduce risk?
- Is there a way to detect incidents before consequences spread?
- Can the feature be turned off or rolled back within a suitable time?
- Can remaining actions finish before risk becomes unacceptable?
- Are there mandatory legal, security, contractual, or policy obligations disallowing exceptions?

Do not propose conditional acceptance if risks have not been described well enough for the decision-maker to understand consequences. Mandatory requirements under law, security policies, contracts, or safety criteria must go through corresponding approval mechanisms; a project team cannot unilaterally waive obligations just by writing "accepted with conditions."

## 5. Acceptance Conditions Must Be Specific and Verifiable

Each condition should be written as a trackable commitment. A practical structure:

> **Condition:** [outcome or action to complete]. **Scope:** [feature, users, environment, or version]. **Owner:** [accountable role or person]. **Due:** [date/time]. **Closure evidence:** [tests, docs, logs, approval, or confirmation]. **If unmet:** [restriction, stop, rollback, or escalation].

Example:

> Before July 15, 2027, the payments team must complete retry and reconciliation testing for the new provider API version. Owner is the payments team lead. Closure evidence includes integration test results for timeouts, resending with the same idempotency key, and verifying no duplicate transactions. If unmet, payments via the new provider must remain disabled.

Conditions must avoid unmeasurable wording:

| Insufficient Wording | Verifiable Wording |
| --- | --- |
| Fix bug soon | Fix `BUG-214` before July 15; re-run 6 linked regression cases and attach results |
| Monitor performance | Monitor API p95 and timeout rate for 7 days; alert when p95 exceeds 800 ms for 5 consecutive minutes |
| Complete documentation | Update runbook for indeterminate transaction statuses; on-call confirms drill completed before wave-two deployment |
| Test more browsers | Complete testing on missing supported browser versions and save results before expanding rollout |

Conditions should not merely describe work like "run more tests." State what kind of evidence confirms risk has decreased or requirements are met.

## 6. Distinguishing Release Conditions and Post-Release Actions

A conditional decision may contain different types of commitments. Distinguish them clearly to avoid accidentally allowing release when a mandatory condition goes unmet.

**Pre-release condition:** must be completed before deploying or enabling the feature. For instance, no critical vulnerabilities in mandatory scope, migration tests passing, verified backup, or security approval.

**Release restriction:** defines how deployment is permitted, such as enabling only for staff, capping at 5% traffic, limiting region, or gating via feature flag.

**Post-release action:** work permitted to complete after conditional release, such as metric monitoring, finishing documentation, or testing an additional uncommon platform. These actions still require an owner and deadline.

**Stop or rollback condition:** signals forcing the team to halt expansion, disable the feature, or roll back. For example, failed transaction rate exceeds threshold for 10 minutes or any confirmed duplicate transaction appears.

Do not record a mandatory pre-release condition as a post-release action merely to meet a deadline. If a prerequisite is unmet, the decision should be rejected or deployment restricted per proper process and authority.

## 7. Who Has Authority to Accept?

Product acceptance and risk acceptance require the right roles. Testing provides evidence, analysis, and recommendations; development explains technical solutions; the product owner evaluates business needs; operations evaluates supportability. Only the authority accountable for risk approves accepting residual risk.

Specific roles depend on the organization, yet should clarify:

- **Proposer:** synthesizes evidence and recommends accept or reject.
- **Risk owner:** accountable for monitoring risk and implementing controls.
- **Approver:** holds authority to accept risk within that scope.
- **Action executor:** completes open work and provides evidence.
- **Closure verifier:** checks evidence showing the condition was met.

One person may fill multiple roles in a small project, yet responsibilities must be clearly documented. For high, sensitive, or independence-required risks, the proposer should not be the sole approver and self-verifier of closure.

A stakeholder staying silent, attending a meeting, or not objecting does not equal acceptance. Explicit documentation of the approver, scope, timing, and conditions is required.

## 8. Records for Conditional Acceptance Decisions

Records should be concise enough to use yet complete enough for others to understand the decision later. Suggested fields:

| Field | Content to Record |
| --- | --- |
| Decision ID | Unique identifier for reference |
| Product and version | Product name, build, commit, or release version |
| Accepted scope | Features, users, environment, region, or rollout wave |
| Criteria and evidence | Evaluated criteria, test results, and evidence sources |
| Open items | Defect IDs, test gaps, limitations, or incomplete dependencies |
| Residual risk | Likelihood, impact, uncertainty, and affected groups |
| Controls | Limits, monitoring, rollback, support, or technical measures |
| Conditions and actions | Required work, owner, due date, closure evidence |
| Stop conditions | Thresholds or events forcing stop, disable, or rollback |
| Validity period | Expiration date or mandatory re-evaluation point |
| Approver | Role, name, or identifier per organizational process, and timestamp |
| Tracking status | Open, in progress, ready for verification, closed, overdue, or revoked |

Records must link to test reports, defects, requirements, risk assessments, and deployment plans. Do not paste entire logs into acceptance minutes; reference accessible evidence sources matching the exact version.

### Short Record Template

```text
DECISION-ID: ACC-2027-014
PRODUCT / VERSION: Checkout Service / release-3.8.0
DECISION: ACCEPTED WITH CONDITIONS
SCOPE: Enable for internal users, maximum 5% of eligible traffic
EVIDENCE: Regression suite 184/186 passed; 2 cases blocked by provider sandbox
OPEN ITEMS:
  - BUG-214: payment status display may lag after provider timeout
RESIDUAL RISK:
  - Some users may see a pending state longer than expected
CONTROLS:
  - Reconciliation job every 5 minutes
  - Alert when pending age exceeds 10 minutes
  - Feature flag and rollback procedure verified
ACTIONS:
  - Owner: Payments team lead
    Due: 2027-07-15
    Closure evidence: Integration tests for timeout and retry
STOP CONDITION:
  - Any confirmed duplicate charge or reconciliation backlog > 30 minutes
REVIEW / EXPIRY: 2027-07-16
APPROVER: Product release authority
APPROVED AT: 2027-07-10 14:00 UTC
```

The template only illustrates structure. Actual values must come from project evidence and processes. Do not guess pass counts, deadlines, or approvers.

## 9. Tracking Remaining Actions

Conditional acceptance is only effective when remaining actions are managed to closure. An action list should include at least:

- Action ID and link to the acceptance decision.
- Description of required outcome, not just task name.
- Ultimately accountable owner.
- Executor person or team if different from owner.
- Due date and intermediate milestones if needed.
- Priority and risk if overdue.
- Evidence required for closure.
- Verifier and current status.

| Status | Meaning | Next Step |
| --- | --- | --- |
| Open | Not started or no confirmed progress | Assign and plan |
| In progress | Currently being executed | Track progress and blockers |
| Ready for verification | Completed per executor, awaiting evidence check | Verifier reviews results |
| Closed | Evidence meeting closure criteria confirmed | Update risk and decision records |
| Blocked | Dependency or obstacle prevents completion | Escalate or update decision |
| Overdue | Past due date without closure | Re-evaluate risk and release continuation rights |
| Cancelled | Action no longer needed due to approved change | Record reason and update related decision |

Do not automatically mark an action closed simply because code was merged or a ticket moved to Done. Verify the exact committed evidence, such as test results on the release build, approved documentation, or operational drills.

## 10. Deadlines, Re-evaluation, and Revoking Acceptance

Conditional acceptance should not remain valid indefinitely. Records must state an expiration date or re-evaluation point. Deadlines should reflect risk level and product change velocity.

Re-evaluate when:

- An action reaches its due date incomplete.
- New defects, production incidents, or risk-increasing evidence appear.
- Scope, version, configuration, or user volume changes.
- Controls fail to work as assumed.
- Changes occur from vendors, regulations, or business requirements.
- A stop condition is triggered.
- The decision expires.

Re-evaluation may lead to one of the following outcomes:

1. **Close condition:** evidence confirms the action is complete and risk decreased as expected.
2. **Approved extension:** rationale, updated risk assessment, active controls, and clear new deadline exist.
3. **Narrow scope:** restrict users, features, or traffic to reduce risk.
4. **Pause or roll back:** risk exceeds threshold, stop condition occurred, or controls failed.
5. **Reject acceptance:** new evidence shows proceeding is unsafe or unsuitable.

Extensions must not be the default action whenever an action goes overdue. Approvers must review the delay reason, current impact, and feasibility of fulfilling the condition. If risk changed, create a new assessment rather than just extending the old date.

## 11. Practical Example: Conditional Release for a Payment Flow

Suppose a new version of Checkout Service completed functional and regression testing. Successful payment, declined payment, and basic refund cases all pass. However, the provider sandbox is unstable, so two timeout cases after the provider received the request could not be fully verified.

The team analyzes the risk as the system showing a pending status for too long or needing reconciliation before retrying. If mishandled, customers might resubmit requests and trigger duplicate charges. Since this risk involves money, the two blocked cases cannot be treated as passed.

The team weighs options:

- Delay the entire release until the sandbox stabilizes and testing finishes.
- Release narrowly to internal staff using test transaction data without processing real payments.
- If independently verified controls exist, deploy with capped traffic, reconciliation monitoring, and quick-kill capability.

Assuming idempotency, reconciliation, and rollback mechanisms have been verified in appropriate scope, the authorized person may approve limited rollout. The decision must clearly record:

1. Enable only for approved user group and traffic level.
2. Do not retry transactions while initial status is unverified; query or reconcile first.
3. Monitor pending transaction counts, transaction age, timeouts, and duplicates.
4. Turn off the feature flag immediately if any confirmed duplicate charge appears or reconciliation backlog exceeds threshold.
5. Payments team completes timeout and retry tests before the set date.
6. Verifier inspects results, then approver reviews expanding scope.

In this example, the decision does not mean the entire payment flow is verified. It permits a restricted scope under controlled, time-bound conditions. If duplicate-prevention mechanisms lack evidence or the feature cannot be turned off quickly, delaying release may be the right option.

## 12. Communicating Decisions to Stakeholders

Decisions must be communicated in clear language so deployment, operations, support, and business staff understand the exact scope.

A conditional acceptance notice should answer:

- Which version or scope is permitted to proceed?
- Which criteria passed and where is the evidence?
- Which issues or gaps remain open?
- What are the potential risks and impacts?
- Which controls must be maintained?
- Which actions need completion, who is accountable, and by when?
- Which conditions force stopping, disabling, or rolling back?
- Who approved and when must it be reviewed again?

Avoid vague statements like "QA approved" if they obscure conditions. State clearly: "permitted limited rollout to internal group until date X; two timeout cases lack evidence; payments team must finish tests and approver re-evaluate before expanding."

Information must be accessible where teams look up release status, defects, and actions. If scope or conditions change, update records and notify affected parties.

## 13. Common Mistakes

- **Verbal acceptance:** lacking approver, scope, or deadline leaves the decision untraceable.
- **Using conditional acceptance to bypass mandatory criteria:** conditions cannot waive legal, security, or safety obligations if processes disallow it.
- **Calling blocked tests passed:** missing evidence must be recorded as not verified.
- **Conditions without owners:** open work easily gets forgotten.
- **No closure evidence:** ticket marked done without proving risk decreased.
- **No expiration date:** temporary exceptions become unreviewed permanent states.
- **No stop conditions:** team does not know when to turn off the feature or roll back.
- **Automatic extensions:** skipping re-assessment of impact and delay reasons.
- **Expanding scope without re-approval:** a decision meant for a small group gets mistakenly applied to all users.
- **Not updating risk after closing actions:** records continue showing old risk levels or miss new risks.

## 14. Checklist Before Recording Conditional Acceptance

- [ ] Product scope, version, users, and environment are clearly stated.
- [ ] Test results are preserved intact and traceable.
- [ ] All open defects, evidence gaps, and limitations are listed.
- [ ] Residual risk is evaluated for likelihood, impact, and uncertainty.
- [ ] Mandatory requirements and non-waivable conditions have been reviewed.
- [ ] Mitigations, monitoring, rollback, or rollout restrictions are feasible.
- [ ] Each action has a target outcome, owner, due date, and closure evidence.
- [ ] Stop conditions and accountable responders are defined.
- [ ] An authorized approver has explicitly consented.
- [ ] Validity period and re-evaluation time are recorded.
- [ ] The decision has been communicated to relevant development, testing, operations, support, and business teams.

## 15. Key Takeaways

- Conditional acceptance is a decision with clear scope, conditions, owners, and deadlines.
- Test results, risk assessments, and acceptance decisions are distinct artifacts; never alter test results to justify a decision.
- Residual risk must be understood across likelihood, impact, detectability, recoverability, and uncertainty.
- Each open action needs an owner, due date, closure evidence, and overdue handling.
- Pre-release prerequisites must finish before deployment; do not convert them into post-release work without proper approval.
- Decisions must state rollout limits, stop conditions, deadlines, and authorized personnel.
- When new evidence arrives or conditions change, re-evaluate; outcomes may close, extend with approval, narrow, pause, or revoke acceptance.

## Self-Check Questions

1. How does conditional acceptance differ from passing test results and a standard release decision?
2. Why can a blocked test case not be recorded as a passed test case?
3. Write an acceptance condition containing scope, owner, due date, closure evidence, and handling if unmet.
4. Who should be accountable for providing evidence, owning risk, and approving residual risk acceptance?
5. Under what circumstances can a low-impact defect be conditionally accepted? What controls are needed?
6. Why does a conditional acceptance decision need a validity period and stop conditions?
7. If an open action becomes overdue and a related production incident occurs, what information and decisions must the team revisit?
8. Draft a conditional acceptance record for a feature you know, including evidence, residual risks, actions, and approver.
