# Aligning Approval Authority for Strategy Changes and Exception Acceptance

Within the validation testing strategy (**VALIDATION_TESTING_STRATEGY**), a testing strategy only has value when everyone understands who is authorized to change it, who is responsible for evaluating impact, and who can accept risk when an agreed criterion is unmet. If decision authority is unclear, teams may arbitrarily drop tests, alter quality thresholds, postpone security checks, or treat an evidence gap as if it were approved.

Governance mechanisms are needed to distinguish two decision types: **strategy changes** and **exception acceptance**. A strategy change adjusts how testing is organized within a defined scope—for example, shifting a group of checks from UI to API, changing regression schedules, or adjusting environment matrices. Exception acceptance allows proceeding even though a specific requirement, criterion, or testing activity has not been fully satisfied. The two decisions may relate yet do not substitute for each other: approving a change to how checks run does not automatically accept residual risk; a waiver for one release does not automatically rewrite long-term policy.

This lesson guides how to define decision authority, classify changes, assess impacts, set up approval workflows, manage waivers and emergencies, maintain decision trails, and handle disagreements. The objective is ensuring every change and exception has clear rationale, scope, accountable owners, expiration, and sufficient evidence for review.

## 1. Why Align on Approval Authority?

### 1.1. Testing Strategy Affects Quality Decisions

A testing strategy governs scope, test levels, coverage, environments, data, execution schedules, quality thresholds, and result handling. Changing one factor alters the kind of evidence the team obtains.

For example:

- Dropping an E2E group may reduce evidence on user journeys.
- Moving verification from UI to API may stop checking visual rendering and interaction.
- Lowering full regression frequency may allow bugs to accumulate longer before detection.
- Relaxing performance thresholds may leave the system unable to meet user expectations.
- Removing authorization checks may increase unauthorized access risk.
- Replacing real dependencies with mocks may leave integration gaps.

Such changes must be evaluated by people who understand objectives, risks, and consequences. Those executing tests directly do not necessarily hold authority to accept all risks resulting from scope reduction.

### 1.2. Exceptions Are Risk Decisions, Not Administrative Formality

Exceptions may be necessary when environments are unready, external dependencies fail, a test cannot run before a deadline, or a requirement cannot yet be satisfied. Yet permitting continuation does not mean the risk vanishes.

An exception must answer:

- Which condition is unmet?
- Which assets, users, or journeys could be impacted?
- Why cannot it be satisfied right now?
- What compensating evidence exists?
- Which mitigations are applied?
- Who holds authority to accept the risk?
- Until when is the exception valid and what conditions invalidate it?

Without this information, the decision easily degrades into an unverifiable verbal nod.

### 1.3. Avoiding Conflicts of Interest and Overstepping Authority

People facing delivery pressure may want to skip tests to hit a release date. People accountable for quality may want to preserve full scope. Those holding risk acceptance authority must weigh business value, impact, obligations, and mitigations.

One person may propose, assess, and implement a change, yet accepting significant risk should belong to a role granted organizational authority. For security, privacy, safety, or compliance risks, input from specialists and obligation owners is required.

### 1.4. Clear Decision Authority Speeds Feedback

Approval mechanisms should not create multi-layer sign-offs for every small tweak. Once impact levels are classified and authority thresholds defined, teams can self-handle low-risk changes while routing major decisions rapidly to the right people.

What needs standardizing is who decides which type of item, minimum required information, and expected response times.

## 2. Distinguishing Strategy Changes, Deviations, and Exceptions

### 2.1. Testing Strategy Changes

A strategy change is an intentional adjustment to how testing is organized or executed. Examples:

- Changing proportions of unit, API, integration, and E2E tests.
- Changing mandatory test suites running on pull requests.
- Adjusting nightly or full regression schedules.
- Modifying browser, device, or environment matrices.
- Shifting a check group from manual to automated.
- Changing how test data is prepared or environments provisioned.
- Adjusting quality thresholds or exit criteria.
- Shifting responsibilities among QA, developers, security, and operations.

Changes may apply long-term, for one release, or only to a module scope. Scope and duration must be explicitly stated.

### 2.2. Deviations from Plan

A deviation is when reality does not unfold per the agreed plan or criteria. Examples:

- Mandatory tests did not run because the environment broke.
- A suite was skipped due to runner resource shortages.
- An environment used the wrong artifact version.
- Prepared data had the wrong state.
- A flaky test failed to deliver reliable results.
- A testing activity slipped behind schedule.

Deviations must be logged and assessed. Do not silently rewrite the plan after results arrive to turn a deviation into completion.

### 2.3. Exceptions or Waivers

An exception is an authorized decision allowing work to proceed while a specific condition remains unmet, with residual risk recorded. Waivers may apply to:

- An unmet quality criterion.
- A mandatory test unable to run.
- An unverified platform or environment.
- An open defect proposed for conditional acceptance.
- A testing activity deferred to another milestone.

A waiver does not alter the truth of test results. If a test failed, the report must still state FAIL. If a test did not run, status stays NOT RUN or BLOCKED. A waiver solely records the risk-management decision permitting continuation within a specific scope.

### 2.4. Emergency Handling

Emergency changes may need execution ahead of normal approval workflows—for example, to restore service or contain a security incident. Even so, there must be a designated authority, bounded actions, documented rationale, and post-stabilization review.

Emergency does not mean zero trail. Define in advance who can trigger the workflow, which actions are allowed, and the deadline to complete post-event review.

### 2.5. Comparison Table

| Decision type | Question to answer | Example | Record to retain |
|---|---|---|---|
| Strategy change | Should the testing approach change? | Move frequent checks from UI to API while keeping representative E2E. | Change approval, scope, effective date, and rollout plan. |
| Deviation | What failed to follow the plan? | Full suite did not run due to test database failure. | Deviation report, impact, and corrective actions. |
| Exception/waiver | Accept proceeding despite unmet conditions? | A low-usage browser remains untested in this release. | Waiver record, residual risk, acceptor, and expiration date. |
| Emergency | Immediate action needed to contain which incident? | Pause rollout or disable feature flag to protect data. | Action log, incident commander, and post-incident review. |

One proposal may require multiple decisions. For instance, permanently changing the full regression schedule is a strategy change; releasing right now while the suite has not run is a separate exception.

## 3. Governance Principles for Decision Authority

### 3.1. Authority Must Match Responsibility and Risk Level

Approvers must understand or be able to receive specialist assessment of a decision's impact. Authority should be defined by:

- Product or module scope.
- Risk severity.
- Type of obligation affected.
- Degree of change to scope and evidence.
- Impact on users, data, and operations.
- Time horizon and number of releases impacted.

Do not grant unlimited approval authority to one role solely because that role owns the release schedule.

### 3.2. Separating Proposer, Evaluator, and Approver

One person may wear multiple hats in small teams, yet for high-risk decisions avoid self-proposing and self-approving without independent review.

- **Proposer:** Describes the change or exception and rationale.
- **Evaluator:** Analyzes technical, testing, security, operational, and business impacts.
- **Approver:** Decides within delegated authority.
- **Implementer:** Executes the change or mitigations.
- **Verifier:** Checks the change was applied properly and evidence updated.

Approvers need not run tests themselves, yet must receive enough information to understand what is being accepted.

### 3.3. Decisions Must Have Specific Scope

Reject broad statements like "skip tests for release" or "QA agreed". Records must state:

- Module, feature, or release.
- Affected tests, criteria, or environments.
- Versions and timeframe.
- Potentially impacted users or assets.
- Application conditions and stop conditions.
- Parts that must still be verified.

A waiver for one test on one browser does not automatically apply to other browsers or subsequent releases.

### 3.4. Do Not Lower Mandatory Requirements Outside Authority

Legal, contractual, security, privacy, or safety requirements may not be waivable by standard project owners. When conflicts arise, escalate to the role or body authorized under organizational policy.

Test strategy approvers do not inherently hold power to waive every obligation. If authority cannot be confirmed, status must remain pending decision or disallowed from proceeding under current conditions.

### 3.5. Decisions Must Be Reviewable

Every change or exception needs rationale, evidence, an accountable owner, and a review deadline. A decision may expire when:

- The release or version concludes.
- Environments or dependencies change.
- Risk increases.
- Mitigations stop working.
- The waiver expires.
- A new incident alters the assessment.

Do not allow temporary exceptions to become permanent default policy merely because no one revisits them.

## 4. Classifying Changes by Impact Level

A classification model helps map changes to appropriate approval tiers. Organizations can adapt the levels below.

### 4.1. Low-Impact Changes

Characteristics:

- Do not reduce check scope for critical risks.
- Do not change quality criteria or release gates.
- Do not affect security, privacy, or compliance obligations.
- Do not alter evidence required for release decisions.
- Easily reversible.

Examples:

- Reordering independent tests.
- Adding diagnostic logs containing no sensitive data.
- Adjusting test labels or metadata.
- Optimizing setup without changing conditions or assertions.

Can be delegated to the test lead or test suite owner for approval per agreed process.

### 4.2. Medium-Impact Changes

Characteristics:

- Alter scope or execution method within one module.
- Carry bounded impact with compensating evidence.
- Do not lower a mandatory gate.
- May require coordination across one or more teams.

Examples:

- Converting some UI tests to API tests while retaining representative journey checks.
- Adjusting execution schedule of a low-risk suite.
- Switching to a newly verified sandbox environment.
- Adjusting fixtures or test data without shrinking target scope.

Typically requires review from test lead and technical owner; product owner or service owner engages when business behavior is affected.

### 4.3. High-Impact Changes

Characteristics:

- Reduce or alter evidence for high risks.
- Modify exit criteria, performance thresholds, or release gates.
- Affect multiple modules, tenants, or user groups.
- Involve security, data, money, or availability.
- Could introduce hard-to-reverse risks.

Examples:

- Removing mandatory authorization checks.
- Relaxing performance thresholds on a core API.
- Skipping full regression before a major release.
- Replacing real dependencies with mocks where integration evidence is required.
- Accepting a bug capable of corrupting transaction states.

Requires cross-functional evaluation and approval from authorities across product, engineering, quality, and relevant specialties. For security or compliance obligations, corresponding role approval is mandatory.

### 4.4. Reference Classification Matrix

| Level | Example impact | Minimum review | Decision |
|---|---|---|---|
| Low | No evidence reduction, no gate changes. | Test owner. | Test lead or delegated owner. |
| Medium | Local change with compensating evidence. | Test lead and technical owner; add product owner if needed. | Scope owner or delegated quality manager. |
| High | Affects critical risk, gates, or multiple systems. | QA, engineering, product, and relevant specialists. | Authorized risk/release owner plus mandatory specialist approvals. |
| Prohibited or out of authority | Violates mandatory obligations or lacks authorization. | Escalate to competent authority. | Cannot be self-approved within the project team. |

Do not classify solely by number of modified tests. Dropping a single authorization test can be more severe than dropping dozens of low-risk UI checks.

## 5. Defining Roles and Approval Authorities

### 5.1. Common Roles

| Role | Decision responsibility |
|---|---|
| Test lead / QA lead | Evaluates scope, coverage, evidence quality, and test strategy impact. |
| Test owner | Explains test purpose, protected risks, and alternatives. |
| Engineering lead / architect | Evaluates technical impact, architecture, dependencies, and reversibility. |
| Product owner / business owner | Evaluates business, user impact, and priorities. |
| Security / privacy / compliance | Evaluates domain obligations and risks; confirms mandatory requirements. |
| Operations / SRE | Evaluates readiness, monitoring, recovery, and operational impact. |
| Release owner / release manager | Coordinates release decisions within delegated scope and aggregates gates. |
| Risk owner | Accepts residual risk within authority limits defined by the organization. |
| Change authority / governance board | Decides broad-scope changes or items exceeding product team authority. |

Role titles may differ across organizations. What matters is clearly defining responsibilities and authorities independent of title names.

### 5.2. Distinguishing Specialist Advice from Risk Acceptance Authority

A security specialist can conclude a control failed and give recommendations. The product owner can evaluate business impact. The release owner can aggregate release status. Yet who holds authority to accept risk must be explicitly designated.

One decision may require multiple signatures for distinct aspects. For example, accepting a vulnerability might require the security owner confirming technical evaluation and an authorized risk owner accepting impact. One party does not substitute for the other.

### 5.3. Sample Decision Authority Matrix

| Decision | Proposer | Evaluator | Final approver |
|---|---|---|---|
| Reordering tests without scope change | Test owner | Test lead | Delegated test lead |
| Changing check method within a module | Test lead | Engineering owner, product owner if behavior affected | Module strategy owner |
| Reducing regression scope for a release | Release/test lead | QA, engineering, product, operations | Release/risk owner per policy |
| Changing security or privacy gates | Security/test lead | Security, privacy/compliance, and engineering | Role holding authority for that obligation |
| Accepting a bug with financial risk | Product/engineering | Finance/business, QA, security if relevant | Authorized risk owner |
| Strategy change across multiple modules | QA/engineering leadership | Affected owners | Change authority or governance board |
| Emergency action to contain incident | Incident commander or designated owner | Technical, security, operations | Incident commander per incident workflow; post-event review |

This table is a reference framework. Teams must record real role names or substitutes, authority limits, and procedures when approvers are away.

### 5.4. Using RACI to Clarify Accountability

RACI can define who executes, who holds ultimate accountability, who is consulted, and who is informed:

- **R – Responsible:** Directly executes or prepares records.
- **A – Accountable:** Ultimately accountable for the decision or deliverable; one clear A role should exist per decision.
- **C – Consulted:** Supplies input before decision.
- **I – Informed:** Notified of decision and impact.

Example:

| Activity | QA lead | Engineering lead | Product owner | Security | Release owner |
|---|---|---|---|---|---|
| Propose test strategy change | R | C | C | C if relevant | I |
| Assess technical impact | C | A/R | C | C if relevant | I |
| Assess evidence gaps | A/R | C | C | C if relevant | I |
| Accept business risk | C | C | A/R per authority | C | C |
| Accept security risk | C | C | C | R/C | A only if authorized; otherwise designated risk owner |
| Consolidate release decision | R/C | C | C | C | A/R per policy |

Do not use RACI to invent approval authority not granted by the organization. The matrix must reflect actual rules and delegation.

## 6. Process for Proposing and Approving Strategy Changes

### 6.1. Step 1: Describe the Change

The proposer must record:

- What is currently applied?
- What is proposed to change?
- Scope of modules, test suites, environments, or releases.
- Reason and problem being solved.
- Effective date.
- Temporary or permanent change.

Descriptions must be concrete enough for reviewers to understand before-and-after differences.

### 6.2. Step 2: Impact and Risk Analysis

Assess:

- Which objectives are supported or impacted?
- Which risks will no longer be checked as before?
- Which existing evidence is lost or altered?
- What compensating evidence exists?
- Impact on users, data, security, and operations?
- Impact on pipeline duration, cost, and resources?
- Impact on other teams or consumers?
- Are any mandatory requirements affected?

Do not state only benefits such as reduced runtime. Point out reduced evidence value and how that risk is controlled.

### 6.3. Step 3: Identify Options and Reversibility

Compare options:

- Keep current strategy unchanged.
- Partial change.
- Limited pilot in one module or cycle.
- Apply change conditionally.
- Defer change until more evidence arrives.

Record rollback steps if the change degrades quality or creates issues. For major changes, run old and new approaches in parallel temporarily to compare outcomes.

### 6.4. Step 4: Obtain Appropriate Specialist Reviews

Send the record to relevant owners. For example:

- QA reviews coverage and evidence.
- Engineering reviews architecture and feasibility.
- Product reviews business impact.
- Security/privacy reviews obligations and data risks.
- Operations reviews readiness, alerts, and recovery.

Dissenting views or conditions must be recorded, not just an "approved" status.

### 6.5. Step 5: Approve by Impact Level

Approvers confirm:

- Scope and duration.
- Understood risks.
- Mandatory conditions and compensating evidence.
- Implementation conditions.
- Monitoring and rollback plan.
- Accountable person.
- Review date.

If a proposal exceeds authority or impacts mandatory obligations, escalate to the competent level. Never infer silence as approval.

### 6.6. Step 6: Implement and Verify Change

Once approved:

- Update test plans, test suites, schedules, or configurations.
- Notify affected teams.
- Verify the change was applied within exact scope.
- Run confirmation checks or pilots if needed.
- Monitor metrics and emerging defects.
- Save evidence and link to the approval decision.

Document approval does not prove actual configuration was updated properly.

### 6.7. Step 7: Post-Change Evaluation

At the agreed date or milestone, check:

- Did the change achieve expected benefits?
- Did new bugs or gaps appear?
- Is evidence still sufficient for quality decisions?
- Should we continue, adjust, or roll back?
- Should general policy be updated?

Pilot changes require exit criteria. Without post-pilot evaluation, temporary changes can persist without formal decision.

## 7. Process for Proposing and Accepting Exceptions

### 7.1. When Is a Waiver Needed?

A waiver may be considered when:

- A mandatory test cannot run due to an uncontrollable dependency.
- An environment or platform is unready.
- A known defect cannot be fixed before release.
- A quality threshold is unmet yet mitigations exist.
- Part of scope is deferred for an assessed reason.
- A testing activity needs extra time with limited compensating evidence.

Not every defect or gap warrants a waiver. If risk cannot be lowered to an acceptable level or no authorized acceptor exists, keep the decision unapproved.

### 7.2. Minimum Waiver Record Contents

A record should include:

1. Waiver ID.
2. Product, module, release, and version.
3. Unmet criterion or activity.
4. Actual result: FAIL, BLOCKED, or NOT RUN.
5. Reason and root cause.
6. Affected assets, users, and workflows.
7. Likelihood, impact, and risk level.
8. Available evidence and missing parts.
9. Mitigations or compensating evidence.
10. Continuation conditions and stop conditions.
11. Proposer, reviewers, and acceptor.
12. Effective date, expiration date, and handler.
13. Remediation or retest plan.

A waiver without an expiration date or accountable person often becomes a permanent exception.

### 7.3. Assessing Compensating Evidence

Compensating evidence can reduce risk yet must state limitations. Examples:

- E2E tests could not run, yet API and integration tests verified part of the flow.
- A secondary browser was unavailable, yet primary browsers were checked.
- A vendor sandbox failed, yet contract tests and mocks verified internal logic.

These evidences are not fully equivalent. Explicitly document unverified parts: rendering on the secondary browser, real dependency behavior, or complete user journeys.

Do not use compensating evidence to claim the original criterion passed if it did not test the same goal.

### 7.4. Waiver Acceptance Conditions

Approvers should verify:

- Does residual risk stay within permitted bounds?
- Are feasible mitigations in place?
- Can rollout, users, or features be limited?
- Are monitoring and incident detection fast enough?
- Is there a rollback or feature-disable plan?
- Is there a clear remediation deadline?
- Do mandatory obligations allow exceptions?
- Does the acceptor hold true authority?

If the answer for mandatory conditions is no, a waiver must not be used to legitimize proceeding.

### 7.5. Tracking and Closing Waivers

Waivers must be tracked like owned work items:

- Remind before expiration date.
- Track remediation actions.
- Reassess when changes or incidents occur.
- Renew only with fresh assessment and re-approval.
- Close when criteria are met or risk no longer exists.
- Save closing evidence and retest results.

Do not auto-renew merely because remediation work is unfinished.

## 8. Emergency Change Procedures and Incident Decisions

### 8.1. When to Use Emergency Procedures

Used when rapid action is required to prevent or contain severe impact, such as:

- Halting a rollout causing data corruption.
- Disabling a feature flag impacting users.
- Revoking exposed credentials.
- Isolating a service leaking data.
- Pausing a job creating duplicate transactions.
- Applying recovery steps to restore service.

Emergency procedures are not routine shortcuts for changes known ahead of time.

### 8.2. Command Authority and Action Scope

Organizations must designate incident coordinators and backups beforehand. The commander needs to:

- Define the impact-containment objective.
- Assign implementers and reviewers where possible.
- Bound scope and duration of actions.
- Record decisions, timestamps, and evidence.
- Notify stakeholders.
- Ensure a verification and recovery plan exists.

If single-approver action must happen during an emergency, document the reason and require independent review right after stabilization.

### 8.3. Post-Incident Review

After handling:

1. Compile timeline, actions, and participants.
2. Identify which changes bypassed normal workflows.
3. Assess impact and residual risks.
4. Verify system state post-recovery.
5. Complete post-event approvals or decision records per policy.
6. Update strategy, tests, and runbooks.
7. Create preventive actions against recurrence.

Post-incident review is not meant to rubber-stamp unauthorized actions; it clarifies accountability, impact, and process improvements.

## 9. Decision Traceability, Communication, and Auditing

### 9.1. Centralized Decision Records

Each change or waiver needs an ID to trace from proposal to implementation and outcome. Records can live in a change management system, issue tracker, or controlled document store.

Information should include:

- Decision ID and type.
- Proposer, reviewers, approver.
- Scope and effective date.
- Related version or release.
- Objectives, risks, and evidence.
- Specialist input and approval conditions.
- Implementation status.
- Review date and outcome.
- Links to test runs, bugs, and release records.

Do not save only a screenshot of an "approved" badge. Preserve decision content and rationale.

### 9.2. Communicating to Affected Parties

Post-approval, notify:

- Development and QA teams.
- Service or module owners.
- Security, privacy, or operations if relevant.
- Release managers.
- Dependent teams or consumers.
- Owners of open follow-up actions.

Notices must state what changed, when it takes effect, who is accountable, and which risks to watch. Test executors need to know which tests remain mandatory and which are bounded by waivers.

### 9.3. Preserving Test Result Integrity

Governance decisions must not falsify execution results:

- FAIL remains FAIL.
- BLOCKED remains BLOCKED.
- NOT RUN remains NOT RUN.
- Waivers are stored separately and linked to results.
- Quarantined tests still require rationale, owner, and expiration.
- Original evidence must be retained per policy.

This allows reviewers to distinguish real technical quality from risk-acceptance decisions.

### 9.4. Periodic Review of Approval Authorities

As organizations evolve, role holders or scopes may shift. Review:

- Who currently holds approval authority for which change types?
- Does authority exceed responsibility?
- Are backup approvers designated?
- Were any decisions approved at the wrong level?
- Are any expired waivers still open?
- Have any temporary changes quietly become defaults?

Approval authorities should be updated whenever roles, org structures, or policies change.

## 10. Handling Disagreements and Conflicts of Interest

### 10.1. Clarifying the Type of Disagreement

Disagreements may involve:

- Facts: Did the test actually run?
- Technical: Is compensating evidence equivalent?
- Risk: How are impact and likelihood assessed?
- Business: Do release benefits justify the risk?
- Authority: Who holds decision power?
- Obligations: Can this requirement be waived?

Separate these questions to avoid unfocused debate.

### 10.2. Relying on Evidence and Agreed Criteria

When disagreements arise, return to:

- Objectives and exit criteria.
- Risks and affected assets.
- Test results and evidence limitations.
- Relevant policies, contracts, or obligations.
- Delegated scope of authority.

If information is insufficient, request more evidence or specialist evaluation. Do not resolve disagreements by downgrading severity labels or deleting tests from reports.

### 10.3. Risk-Based Escalation

If owners cannot align, escalate the decision to a higher authority per matrix. For security, privacy, safety, or compliance risks, escalate to the corresponding specialist or governing body.

While awaiting decision, keep status unapproved. Never assume deadlines or silence imply acceptance.

### 10.4. Recording Minority Opinions and Conditions

If a specialist objects, their opinion and rationale must be recorded. The decision maker may reach a different conclusion within their authority, yet must state rationale and mitigations. This helps the organization understand how risks were identified and weighed.

## 11. Example: Approving a Pre-Release Exception

Suppose a release changes the checkout flow. Full regression ran, yet tests on a secondary browser are BLOCKED due to a browser grid outage. Primary browsers passed; API, integration, and primary-browser E2E found no defects. The secondary browser remains inside the product's support matrix.

### 11.1. Pre-Proposal Assessment

The team must determine:

- Which browser and versions are affected.
- Usage share of that browser.
- Whether the change affects CSS, JavaScript, storage, or APIs.
- Which tests did not run and which risks they protect.
- To what extent other browser evidence compensates.
- Whether another environment or rerun is possible before release.
- Whether rollout can be limited or client errors monitored post-deployment.

Do not conclude the secondary browser passes simply because primary browsers pass.

### 11.2. Waiver Record

The record may note:

- Scope: One browser matrix item for a specific release.
- Status: Secondary browser tests BLOCKED due to infrastructure.
- Risk: Display or interaction bugs appearing only on that browser.
- Available evidence: API/integration pass and primary browser UI pass.
- Mitigation: Manual check on an alternate supported device if possible, client error monitoring, and limited rollout if needed.
- Action: Restore browser grid and rerun before expiration date.
- Owner: QA automation owner.
- Approver: Release/risk owner per authority matrix.
- Expiration: Defined date or next scheduled release milestone.

### 11.3. Decision and Tracking

If the authorized role accepts the risk, the release may proceed within documented scope. Secondary browser test status stays BLOCKED; the waiver links separately. Once the browser grid is restored, the team must rerun, update evidence, and close the waiver.

If assessment shows the change directly touches critical behavior unique to the secondary browser, mitigations may be insufficient. In that case, the approver must deny the waiver or require delaying the release.

## 12. Strategy Change and Waiver Record Templates

### 12.1. Strategy Change Proposal Template

~~~text
CHANGE ID:
Change name:
Proposer:
Proposal date:
Module / release scope:
Current strategy:
Proposed change:
Rationale and expected benefits:

Affected objectives:
Reduced risks:
Risks that may increase:
Affected tests / evidence:
Compensating evidence:
Impact on environments, data, and resources:

Impact level:
QA input:
Engineering input:
Product input:
Security / Privacy / Operations input:
Approval conditions:
Implementation plan:
Rollback plan:
Approver:
Effective date:
Re-evaluation date:
Post-implementation outcome:
~~~

### 12.2. Waiver / Exception Acceptance Template

~~~text
WAIVER ID:
Product / module / release:
Proposer:
Proposal date:

Unmet criterion or activity:
Actual status (FAIL / BLOCKED / NOT RUN):
Reason and root cause:
Affected assets / users / workflows:
Risk and severity:
Available evidence:
Evidence gap:
Mitigations:
Compensating evidence and limits:

Continuation conditions:
Stop / rollback conditions:
Remediation action:
Owner:
Specialist reviewer:
Risk owner / approver:
Effective date:
Expiration date:
Review date:
Waiver status:
Closing evidence:
~~~

### 12.3. Pre-Approval Checklist

- [ ] Decision type is clearly distinguished: change, deviation, waiver, or emergency.
- [ ] Scope, version, and duration are specified.
- [ ] Affected objectives and risks are described.
- [ ] Available evidence and missing parts are presented honestly.
- [ ] Compensating evidence states clear limitations.
- [ ] Impact level and approval tier are appropriate.
- [ ] Necessary specialists were consulted.
- [ ] Approver holds actual authority.
- [ ] Mitigations and stop conditions are defined.
- [ ] Owner, expiration, and review plan exist.
- [ ] Legal, contractual, and mandatory policy obligations are respected.
- [ ] Original test results are not altered to reflect a waiver.

## 13. Common Mistakes

- **Letting proposers self-accept all risks:** Creates conflicts of interest and oversteps authority.
- **Not distinguishing strategy changes from waivers:** Conflating long-term policy shifts with temporary exceptions.
- **Verbal or chat approvals without scope:** Hard to trace and easily overbroadly interpreted.
- **Using job title instead of delegated authority:** Senior roles may lack power to waive specialist obligations.
- **Failing to evaluate lost evidence:** Runtime savings are noted while new risks go unexamined.
- **Treating waivers as PASS:** Distorts test results and quality reports.
- **Lacking expiration dates:** Temporary exceptions become permanent.
- **Accepting exceptions to mandatory requirements without authority:** Risks violating obligations or policies.
- **Omitting dissenting opinions:** Loses vital context for future reviews.
- **Not checking implementation post-approval:** Docs are signed while live systems ignore the decision.
- **Skipping review after emergency changes:** Temporary workarounds persist unchecked.
- **Failing to notify affected teams:** Tests keep running under old strategies or misread scope.

## 14. Approval Governance Audit List

- [ ] Catalog of decision types and impact levels exists.
- [ ] Approval authority ties to specific scope and responsibility.
- [ ] Proposer, reviewer, approver, and implementer are distinguished.
- [ ] Substitutes exist when approvers are away.
- [ ] Security, privacy, safety, and compliance risks have separate review paths.
- [ ] Strategy changes include impact analysis, rollout plan, and rollback.
- [ ] Waivers include evidence, residual risk, mitigations, owner, and expiration date.
- [ ] FAIL, BLOCKED, and NOT RUN statuses remain intact.
- [ ] Decisions are centrally stored and traceable to releases/test runs.
- [ ] Affected teams are notified.
- [ ] Decisions are re-evaluated upon expiration or context change.
- [ ] Emergency workflows have commanders and post-event reviews.
- [ ] Approval authorities are reviewed periodically.
- [ ] Closed exceptions have evidence and tracked remediation actions.

## Conclusion

Approval authority for strategy changes and exception acceptance must align with decision type, scope, and risk level. Strategy changes modify how testing works; waivers record acceptance of a gap or unmet condition within a specific scope; both require impact evaluation, authorized owners, explicit conditions, and clear expiration. When proposal, review, approval, and execution roles are delineated, test results remain intact, and decisions are trailed and revisited, organizations handle change flexibly while maintaining transparency and accountability for quality risk.
