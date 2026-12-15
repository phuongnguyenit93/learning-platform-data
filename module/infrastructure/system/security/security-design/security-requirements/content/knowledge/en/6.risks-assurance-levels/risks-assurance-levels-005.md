# Risk Owner

## 1. Lesson Objectives

In the **Risks and Assurance Levels** chapter, identifying a security risk is not enough to change the system. Someone must be accountable for driving that risk to a decision: how to treat it, who executes it, what evidence is needed, whether residual risk may be accepted, and when it must be reviewed again.

**Risk owner** is the role accountable for managing a risk within an assigned scope and ensuring related decisions are made with proper authority. This role connects business consequences with security requirements and technical evidence.

After this lesson, learners can:

- Choose a risk owner appropriate to the impact and scope of a risk.
- Distinguish the risk owner from the system owner, control implementer, and risk acceptance approver.
- Translate risk treatment decisions into concrete, measurable, verifiable security requirements.
- Determine the level of evidence required before assessing residual risk.
- Track decisions, exceptions, responsibility handoffs, and events requiring reassessment.

Roles, risk levels, and deadlines in this lesson are illustrative conventions for a hypothetical organization. In practice, use the organization's approved delegation mechanisms and criteria.

## 2. What Is a Risk Owner Accountable For?

The risk owner must ensure a risk has:

1. A sufficiently clear description of the asset, scenario, consequences, and impact scope.
2. An evidence-based assessment showing both assumptions and uncertainties.
3. A treatment option decided or routed to the proper authority.
4. Implementers, resources, deadlines, and corresponding security requirements.
5. Evidence confirming outcomes, rather than merely recording task completion.
6. A decision on residual risk within permitted bounds.
7. Tracking, review, and escalation mechanisms when conditions change.

For example, a risk of exposing invoices across customer organizations may require changes to APIs, permission policies, file stores, and export jobs. The risk owner does not necessarily fix those components personally, yet must track them so the entire treatment plan has owners and gets verified.

### 2.1. Accountability Must Be Paired with Ability to Act

A person merely listed in a risk table without coordination authority, access to information, or a path to request resources cannot effectively perform the role.

A risk owner needs the ability to:

- Understand and confirm impacts within their managed scope.
- Request information, plans, and evidence from relevant teams.
- Propose or coordinate priorities, resources, and changes within delegated scope.
- Escalate out-of-authority decisions to the proper approver.
- Maintain risk status and request reviews when signs of change appear.

One person is not required to hold absolute authority over every system. For cross-team dependencies, sufficiently clear coordination and escalation mechanisms are needed so they can fulfill their accountability.

### 2.2. Owning a Risk Does Not Automatically Include All Approval Authority

Separate two questions:

- **Who is accountable for managing the risk through to a decision and tracking that decision?**
- **Who holds authority to accept the consequence level and residual risk in this case?**

The two roles may overlap if permitted by the organization. They may also differ—for instance, a risk owner manages a product, while accepting high risk must be decided by a business unit leader.

Do not infer acceptance authority solely because someone is labeled risk owner. Conversely, when a decision requires a higher level, the risk owner continues coordinating and tracking; accountability does not vanish after one escalation.

### 2.3. This Is an Ongoing Risk Management Role

An accepted risk still needs someone monitoring conditions and expiration dates. A mitigated risk can return when architecture or configuration changes.

Do not use a "handled" label to lump distinct states together:

| Status | Meaning to Convey |
| --- | --- |
| Treatment selected | Decision made, not necessarily implemented |
| In progress | Tasks and implementers assigned, evidence incomplete |
| Verified | Verification results exist for a specific scope and version |
| Residual risk accepted | Decision made by proper authority, with conditions and expiration |
| Monitoring | Requires tracking assumptions, controls, and change events |
| Closed | Basis exists that tracking is no longer needed per approved closure rules |

Do not assume "accepted" means "zero risk remaining."

## 3. Distinguishing Related Roles

| Role | Primary Focus of Responsibility | Example in Invoice Export Risk |
| --- | --- | --- |
| Risk owner | Coordinate decisions and manage risk within scope | Enterprise billing business owner |
| System owner | Manage system architecture, operations, and lifecycle | Billing platform lead |
| Data owner | Decide data usage, classification, and sharing within authority | Invoice data governance role |
| Control owner | Maintain effectiveness of a specific control | Team managing permission policy or file download control |
| Task implementer | Build, configure, or fix part of the solution | Engineer fixing the invoice export API |
| Verifier / assessor | Gather and evaluate evidence within scope | Assigned tester or independent reviewer |
| Acceptance authority | Approve residual risk within delegated bounds | Business unit director per internal policy |

One person may hold multiple roles when permitted, provided records state which capacity they are acting in. If policy requires independent verification or approval, role combinations must be checked against that requirement.

### 3.1. A Bug Fixer Is Not Implicitly the Risk Owner

An engineer may understand the technical root cause yet lack authority to decide how much business consequence the organization accepts. Assigning a ticket to an engineer only identifies the task implementer.

Example:

- "API team fixes permission checks before Friday" is task assignment.
- "Business owner is accountable for coordinating treatment of invoice exposure risk and seeking a decision when thresholds are exceeded" is risk management assignment.

Both are needed so work does not finish technically while leaving scope and residual risk decisions unaddressed.

### 3.2. Security Teams Do Not Automatically Own All Risks

The security team can assist with threat identification, control evaluation, requirement proposals, and evidence verification. However, consequences may fall on a product or operation where the security team lacks decision authority.

For risks belonging to the security platform itself, the platform owner may be the appropriate risk owner. Choose based on actual impact and authority rather than the label "security issue."

### 3.3. Vendors and External Parties

A vendor may be responsible for operating a control or meeting a contractual commitment. The consuming organization still needs an internal role tracking risk to its own operations.

Transferring part of costs or duties does not eliminate all remaining consequences. The risk owner must know which part was transferred, which part remains, and what evidence shows commitments are met.

## 4. Selecting and Recording the Risk Owner

### 4.1. Selecting by Impact Scope and Coordination Authority

A selection approach:

1. Identify the impacted business objective or asset.
2. Identify who is accountable for that objective or asset.
3. Verify whether they can coordinate the treatment plan.
4. Define decision limits and escalation paths clearly.
5. Record the current assignee, backup, and acknowledgment of responsibility.

Examples:

| Risk | Potentially Suitable Role | Conditions to Verify |
| --- | --- | --- |
| Exporting invoices to wrong customer | Invoice business owner | Can coordinate product, data, and operations |
| Shared pipeline deploys bad code across products | Release platform owner | Has coordination mechanisms with affected products |
| Loss of reconciliation data recoverability | Reconciliation service or business owner | Has authority to propose recovery targets and resources |
| Vendor drops support for critical component | Dependent service owner | Has decision path to upgrade, replace, or narrow scope |

These are selection suggestions, not a mandatory list of job titles.

### 4.2. Cross-Team Risks Need a Clear Single Point of Accountability

A risk record should have one clearly identified accountable point of contact. Other teams may own component controls or sub-tasks.

If an organization uses a committee as the decision body, record the coordinator, decision process, and how outcomes are documented. Entering "relevant teams" does not tell anyone who acts when schedules slip.

A large risk can be split into component risks when scope, consequences, and decision authorities differ. Still, someone must track cumulative impact if components combine into a larger scenario.

### 4.3. Minimum Assignment Record

Should include:

- Risk identifier and assigned scope.
- Risk owner role and current individual assignee.
- Date accountability was accepted.
- Decision authority limits.
- Approving authority when limits are exceeded.
- Control owners and dependency contacts.
- Next review cycle and escalation trigger events.

When personnel change roles, hand off open risks, active decisions, overdue tasks, exceptions, and evidence. A deactivated email address is not an accountability management mechanism.

## 5. Responsibilities Across the Risk Treatment Lifecycle

### 5.1. Clarify the Scenario Before Choosing a Solution

A useful description takes the form:

> **Threat actor or event + enabling condition + affected asset + consequence.**

Example:

> A logged-in user can modify organization scope in an invoice export job because the service trusts a client-supplied value, resulting in an export file containing another organization's data.

Saying "API is insecure" is insufficient to assign ownership, assess, or write acceptance criteria.

The risk owner must confirm impact and scope. Engineering, data, and security teams assist in clarifying conditions, attack paths, and assumptions.

### 5.2. Distinguishing Pre-Treatment Risk, Target, and Actual Outcome

| Concept | Meaning |
| --- | --- |
| Pre-treatment risk under review | Assessment under current conditions and stated assumptions |
| Target risk | Expected level after controls are deployed and work as intended |
| Assessed residual risk | Post-treatment assessment based on real evidence and remaining limits |

Do not treat target risk as an achieved outcome. A plan saying "will add authorization checks" does not prove permissions are checked across APIs, background jobs, file stores, and caches.

Nor should risk levels be lowered by subtracting fixed bug counts or using a single technical score to represent overall impact. Re-examine the scenario, likelihood, consequences, control effectiveness, and uncertainty.

### 5.3. Selecting Options and Tracking Execution

Treatment directions may include:

- **Avoid:** drop a feature or change workflows to eliminate the scenario within defined scope.
- **Mitigate:** implement controls reducing likelihood or consequences.
- **Share or partially transfer:** use agreements or other mechanisms while assessing what remains.
- **Accept:** decide to bear residual risk within permitted bounds.

A plan may combine options. For example, pausing bulk export while adding authorization is a scope decision requiring clear reopening conditions.

The risk owner must ensure the plan has implementers, deadlines, resources, security requirements, and verification criteria. When resources are lacking or dependencies slip, escalate; leaving a ticket open does not replace a risk management decision.

## 6. Risk Owner and Assurance Level

**Assurance level** in this lesson is substantiated confidence that security requirements are deployed and operating within the scope examined. It depends on quality, coverage, relevance, and required independence of evidence.

Assurance level is not risk level. You can have:

- A risk rated high with strong assessment evidence.
- A risk recorded as low yet backed by weak evidence, making the conclusion unreliable.
- A control working in a test environment without evidence that production configuration matches.

The risk owner needs to know what conclusions rest upon, what gaps remain, and whether those gaps alter decisions.

### 6.1. Choosing Evidence Depth by Consequence and Uncertainty

The three groups below are learning conventions, not certification tiers:

| Evidence Group | Potentially Required Content | When Potentially Appropriate |
| --- | --- | --- |
| Basic | Requirement tests, configs, result traceability, and team review | Narrow scope, low assessed impact, and familiar implementation |
| Enhanced | Design review, negative path tests, failure conditions, integration, and deployment config | Sensitive data, multiple trust boundaries, or many affected users |
| Scoped independent verification | Someone not directly implementing reviews evidence and performs assigned evaluation | Major consequences, complex controls, or policy mandates independence |

Do not choose a lower level just because time is short. When required evidence is unmet, gather more, narrow scope, defer the decision, or escalate per approved rules.

Independent evidence also has boundaries. An assessment report is only valid for the stated scope, point in time, configuration, and methodology.

### 6.2. Questions a Risk Owner Should Ask Before Concluding

- Which requirement and version does the evidence tie to?
- Were forbidden access paths, error paths, and background jobs tested?
- Does the tested configuration represent the deployment target?
- Are identity, data, key, and logging dependencies within scope?
- Are there failed results or untested cases?
- Does the verifier meet defined competence and independence criteria?
- Does the conclusion still hold after the latest change?
- Are key assumptions backed by monitoring mechanisms?

A list of tools executed or test case counts does not fully answer these questions.

### 6.3. Mandatory Requirements vs. Acceptance Authority

Distinguish:

- Residual risk that may be accepted under policy.
- Mandatory requirements the current decision-maker lacks authority to waive.
- Exceptions valid only when approved by the proper authority under a separate process.

For example, a risk owner cannot unilaterally drop a data-isolation requirement designated as a mandatory release gate merely by signing "accept risk."

If it is unclear whether a requirement is waivable, verify authority and requirement origin. Risk acceptance is not a substitute for clarifying obligations.

## 7. End-to-End Example: Cross-Organization Invoice Export Risk

### 7.1. Scope and Assignments

An invoice service serves multiple customer organizations. Users are authorized to export their own organization's invoices. Export jobs run in the background and save files for later download.

Risk `R-INV-007` is described:

> If the service uses an organization scope supplied by the client request without reconciling against current identity and permissions, a user could generate or download another organization's invoice file, disclosing business data.

Hypothetical assignments:

| Item | Role |
| --- | --- |
| Risk owner | Enterprise billing business owner |
| API and export job control owner | Invoice service engineering team |
| Platform identity and permission owner | Access management team |
| File store control owner | Storage platform team |
| Investigation logging control owner | Observability operations team |
| Verifier per example independence rule | Assessor who did not directly implement changes |
| Residual risk approver | Business unit leader, within delegated limits |

The risk owner confirms impacts on customers and business, coordinates schedules, and submits decisions. Control owners remain responsible for maintaining their assigned controls.

### 7.2. Treatment Decisions and Reopening Conditions

Suppose initial assessment shows the current export path can cross organization boundaries. The chosen plan is:

1. Pause affected export functionality for live data.
2. Add authorization checks at job creation, job execution, and file download steps.
3. Protect the file store and access trails.
4. Verify allowed paths, forbidden paths, and error conditions.
5. Re-assess residual risk and seek approval before reopening the feature.

Pausing a feature also carries business impact. The risk owner must record pause scope, decision-maker, workarounds if any, and reopening conditions.

Deploying the fix does not automatically satisfy reopening conditions. Mandatory requirements and corresponding evidence must still pass.

### 7.3. Translating into Security Requirements

Thresholds below are assumptions for this example.

| ID | Requirement | Acceptance Criteria | Control Owner |
| --- | --- | --- | --- |
| SR-INV-01 | API must determine organization scope from verified identity and permissions; any client-sent scope must be validated | Swapping org ID or invoice ID does not allow reading or exporting out-of-scope data | Invoice service team |
| SR-INV-02 | Users with bulk export permission must satisfy multi-factor authentication before using that function | Users failing the condition are blocked; qualifying users still undergo permission and scope checks | Access management and service teams |
| SR-INV-03 | Background jobs must verify permissions before generating content; downloads must recheck file permissions | Revoking permission after queuing or prior to download prevents file delivery once revocation takes effect | Invoice service team |
| SR-INV-04 | Export permission revocation must take effect on all new request paths within at most 5 minutes | Measured from system revocation confirmation; tested via old sessions, permission caches, background jobs, and downloads | Access management and service teams |
| SR-INV-05 | Export files must not be publicly accessible; storage and transit must use policy-approved encryption | Test unauthenticated download, swapped downloader subject, and out-of-scope identity read; no content received | Storage platform and service teams |
| SR-INV-06 | Every export request, job execution, and download must generate correlated audit events; do not log invoice content or credentials | Reconcile all three steps across allow and deny tests; synthetic marker values do not appear in logs | Service and observability ops teams |
| SR-INV-07 | When permissions or organization scope cannot be determined, the system must refuse generating and serving content | Simulate permission and scope data dependency failures; no fail-open behavior serving data | Service and access management teams |
| SR-INV-08 | After config or data recovery, re-verify organization isolation and file access rights before reopening export | Recovery drill with files and permissions from multiple organizations; cross-org tests remain denied | Service and platform teams |

Each requirement must link to risks and test IDs. Implementation teams may break down detailed tasks, while the risk owner must see which requirements lack owners or have unresolved dependencies.

The 5-minute window in SR-INV-04 is an explicit bound, not instant revocation. The risk owner must understand and factor any remaining access window into the assessment; if no lag is permissible, the requirement must change.

### 7.4. Example Minimum Verification Matrix

| Subject or Scenario | Expected Outcome |
| --- | --- |
| User permitted to export own organization | Receives only in-scope data |
| User permitted to export in A requests B's data | Denied at both API and background job |
| User A receives B's file URL | Cannot download content |
| User whose permissions were revoked | All new request paths blocked within specified limit |
| Job created before permission change | Rechecks rather than relying solely on enqueue-time decision |
| Permission service fails | Does not serve data via a default-allow branch |
| Files remaining after recovery | Permissions and isolation remain accurate before reopening access |
| Error-path logs | Contain allowed investigation details, no invoice payload |

A single API test does not cover every path in the table. If a path remains unverified, the record must reflect that gap.

## 8. Evaluating Results and Deciding Residual Risk

### 8.1. Relying on Proven Control Effectiveness

After implementation, the risk owner and supporting roles review:

- Which requirements passed and within what scope.
- Which cases were untested or non-representative of production.
- Which dependencies could cause controls to fail.
- Whether any findings remain open.
- How residual risk changed compared to pre-treatment assessment.
- Whether uncertainty permits making a decision.

Suppose all example requirements pass, deployment configs are reconciled, and the verifier completes their assigned scope. The organization may assess residual risk as low under internal criteria, with rationale and limitations clearly documented.

Do not infer a low level merely because all executed tests passed. Inspect coverage and scope before relying on those results.

### 8.2. Types of Decisions to Distinguish

| Decision | Conditions and Implications |
| --- | --- |
| Request additional evidence | Insufficient basis; cannot yet be considered at target risk level |
| Continue mitigation | Gaps require remediation; must have plan and owner |
| Reduce or stop scope | May only operate within permitted bounds |
| Accept residual risk | Proper authority, does not violate mandatory requirements, has conditions and expiration |
| Escalate | Exceeds decision limits, conflicting requirements, or consequences exceed managed scope |

"Accept if fixed later" mixes completion conditions with current decisions. Record clearly what is permitted right now, what conditions must be met first, and who confirms.

### 8.3. Acceptance Records Must Support Independent Review

Minimum contents:

- Risk ID, scenario, and scope.
- Risk owner and approving authority.
- Residual risk level, methodology, rationale, and uncertainties.
- Related requirements, controls, and evidence.
- Open findings and why acceptable, if any.
- Conditions for maintenance, monitoring, and response.
- Effective date, expiration date, and review cycle.
- Events requiring decision reassessment.
- Permitted outcome: release, limited operation, or continued pause.

A decision must have an end date or suitable review rule. Do not rely on an old signature to cover major unassessed changes.

Having an expiration date also does not allow ignoring change events beforehand. A core control failure may force immediate pause or scope reduction per approved process.

## 9. Example Governance and Decision Record

The YAML snippet below is an illustrative record after hypothetically completing implementation, verification, and approval steps in the example. It does not represent a real decision or a mandatory format:

```yaml
riskId: R-INV-007
title: cross-tenant-invoice-export
riskStatus: monitored

scenario:
  assetReference: DATA-INVOICE-001
  threat: "User requests or downloads an invoice file outside their granted organization."
  enablingCondition: "Organization scope is not checked consistently."
  consequence: "Disclosure of another organization's business data."

ownership:
  riskOwnerRole: enterprise-billing-owner
  currentAssigneeReference: ROLE-ASSIGNMENT-DEMO-01
  acceptanceAuthorityRole: business-line-director
  authorityPolicyReference: RISK-AUTHORITY-DEMO-V1

assessment:
  methodReference: INTERNAL-QUALITATIVE-DEMO-V1
  beforeTreatment: high
  targetAfterTreatment: low
  assessedResidual: low
  rationale: "In-scope requirements have been verified and configurations reconciled."
  limitations:
    - "Conclusion applies only to the version and access paths stated in the evidence."
    - "Effective time of permission revocation is specified at at most 5 minutes."

treatment:
  approach: mitigate
  implementationStatus: verified
  requirementReferences:
    - SR-INV-01
    - SR-INV-02
    - SR-INV-03
    - SR-INV-04
    - SR-INV-05
    - SR-INV-06
    - SR-INV-07
    - SR-INV-08

assurance:
  verificationScopeReference: SCOPE-INV-DEMO-01
  verifierRole: independent-security-reviewer
  evidenceReferences:
    - EV-INV-AUTHORIZATION
    - EV-INV-ASYNC-DOWNLOAD
    - EV-INV-CONFIG-LOG-RESTORE

decision:
  type: accept-residual-risk
  approvalReference: DEC-INV-DEMO-01
  approvedByRole: business-line-director
  effectiveAt: "2026-12-01T00:00:00Z"
  expiresAt: "2027-03-01T00:00:00Z"
  nextReviewAt: "2027-01-01T00:00:00Z"
  permittedScope: "Invoice export feature within the verified version scope."
  conditions:
    - "No unmet mandatory requirements within the opened scope."
    - "Maintain verified authorization, file store, and audit controls."
    - "Re-assess before adding export paths or changing organization resolution."

monitoring:
  controlOwnerReferences:
    - invoice-service-team
    - access-platform-team
    - storage-platform-team
    - observability-team
  reassessmentTriggers:
    - tenant-scope-model-change
    - new-export-or-download-path
    - material-access-control-failure
    - relevant-security-incident
    - approval-expiry
```

High and low levels in the example are hypothetical outputs of an internal methodology, not a universal standard calculation. In real records, the methodology must define criteria clearly enough for approvers to see why the conclusion fits.

Evidence references must point to inspectable content:

| Reference | Minimum Example Content |
| --- | --- |
| EV-INV-AUTHORIZATION | Version, environment, synthetic identities, organization scope, and allow/deny test results |
| EV-INV-ASYNC-DOWNLOAD | Queuing tests, permission changes, downloads by other subjects, and revocation timing measurements |
| EV-INV-CONFIG-LOG-RESTORE | Config reconciliation, log fields, file store protection, and post-restore drills |

Merely filling in an evidence ID without corresponding content creates zero assurance.

### 9.1. Protecting Decision Record Integrity

Risk records are themselves data requiring governance. Define who may edit assessments, who may record approvals, and how changes are traced.

Someone permitted to update progress is not necessarily permitted to change the approver or mark a decision approved. Material changes require identity, timestamp, before/after content, and rationale.

Attached evidence must be protected according to its content. Reports containing customer data, configuration details, or exploit info must not become public merely by residing in a risk management record.

## 10. Post-Decision Monitoring and Escalation

### 10.1. Identifying Events Requiring Reassessment

The risk owner must monitor at least changes that can invalidate prior bases:

- Adding data types, customers, or business scope.
- Changing organization boundaries, permission models, or service identities.
- Adding new APIs, download paths, background jobs, or storage locations.
- Changing vendors or critical dependencies.
- Finding controls failing to work as proven.
- Emerging incidents or relevant threat intelligence.
- Expiring exceptions or acceptance decisions.
- Changes to owners, decision authority, or remediation resources.

Reassessment can focus on impacted portions if scope can be justified. If changes affect core assumptions, expand review scope accordingly.

### 10.2. When Must Escalation Happen?

Typical situations:

| Situation | Action Required from Risk Owner |
| --- | --- |
| Risk exceeds acceptable limits | Submit to proper authority with options and evidence |
| Remediation slips so operating conditions no longer hold | Request decision on schedule, scope, or pausing feature per policy |
| Two teams disagree on implementer | Surface ownership gap and escalate to coordinating level |
| Unclear whether a mandatory requirement can be waived | Verify requirement source and authority before proceeding |
| Insufficient or conflicting evidence | Gather additional evaluation; do not mark passed just to hit schedule |
| Decision expired without review | Execute defined expiration action; do not auto-renew |
| Personnel change leaves no point of contact | Request confirmed designation and handoff |

A sent notification or held meeting does not constitute approval. Outcome, decision-maker, scope, and timestamp must be clear enough to execute.

### 10.3. Verifiable Governance Requirements

For example, an organization may specify:

| ID | Illustrative Requirement | Verification Method |
| --- | --- | --- |
| GOV-RO-01 | Before relevant release decisions, each in-scope risk must have a confirmed risk owner and approval path | Reconcile risk list with assignment and authority records |
| GOV-RO-02 | A risk may only be marked "verified" with evidence linked to requirements, version, and scope | Attempt updating status while omitting each component; system or process must block |
| GOV-RO-03 | Acceptance decisions must have an adequately authorized approver, scope, conditions, and expiration | Inspect records; test under-privileged role or decision missing expiration per policy |
| GOV-RO-04 | Changes affecting organization boundaries or data export paths must trigger reassessment before opening new scope | Use a sample change, reconcile assessment outcomes and feature-opening decision |

These requirements must be realized via suitable processes or tooling. A mandatory field only checks presence; confirming the named person actually holds authority still requires a verification mechanism.

### 10.4. Metrics Supporting Accountability Management

Trackable metrics:

- Number of risks lacking a confirmed owner.
- Number of overdue treatments by priority.
- Number of acceptance decisions nearing or past expiration.
- Number of risk-treatment requirements lacking a control owner.
- Number of residual risk conclusions missing required evidence.
- Time from detecting a material change to completing reassessment.

Example:

> Ratio of risks with valid owner = in-scope risks with confirmed accountable owner and proper decision path / total active risks requiring management in the same scope.

The denominator must reflect all risks actively managed, including newly identified ones—not just items whose assignment already completed.

Closed risk counts alone should not be viewed as proof of good management. Examine closure rationale, control status, and events requiring reopening.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assigning all risks to the security team | Business decisions lack someone with proper authority | Select owner by impact and coordination authority |
| Assigning the ticket fixer as owner | Someone implements tasks, no one decides business consequences | Separate technical execution from risk management |
| Writing "relevant teams" | When schedule slips, nobody coordinates | Name one accountable point of contact and clear dependencies |
| Picking someone without authority or escalation path | Accountability exists only on paper | Document authority limits, resources, and decision levels |
| Using target risk as residual risk | Accepting based on unverified plans | Re-assess using real evidence |
| Assuming signing acceptance waives any requirement | Exceeds authority or bypasses mandatory conditions | Verify requirement source and waiver authority |
| Evaluating all controls with one scan | Misses authorization logic, background jobs, and configs | Choose evidence by scenario and assurance level |
| Treating acceptance decisions as valid forever | Major changes still rely on stale basis | Set expiration, conditions, and reassessment triggers |
| Handing off to vendor and stopping tracking | Nobody manages remaining organizational consequences | Keep internal owner and verify commitments |
| Closing risk when ticket finishes | Work done but safe conditions remain unproven | Separate implementation, verification, and decision statuses |
| Changing owner by overwriting a name | Loses history, active tasks, or exceptions | Perform confirmed handoff and preserve audit trail |
| Reporting "no incidents" as sufficient evidence | Unknown whether controls actually block scenario | Use appropriate tests, reviews, and operational data |

## 12. Applied Exercise

A multi-customer reporting service just added bulk data download. The QA lead was entered as risk owner because they found the bug.

This person can request retesting but cannot coordinate the development team, decide release scope, or propose resources. The API fix ticket is closed. File download paths and background jobs have not been tested. The risk register lists residual level as low because "bug fixed."

The team plans to open the feature tomorrow and asks the QA lead to sign acceptance.

Tasks:

1. Identify gaps in ownership, authority, and evidence.
2. Propose a role suitable as risk owner and how to confirm fit.
3. Assign control owners for API, background jobs, and file store.
4. Write two security requirements with acceptance criteria.
5. State what current decision can be made and what info is needed before opening the feature.
6. Propose two events that must trigger future reassessment.

### Self-Check Hints

- The person who found the bug is not automatically suited as risk owner. Check impact management authority, coordination capability, and escalation path.
- The reporting product or business owner may fit if given proper scope and authority. Do not merely swap job titles in a table; the assignee must confirm accountability.
- API, job, and storage teams can own component controls. The risk owner tracks the overall treatment plan.
- One requirement can mandate file permission checks at download time; testing link transfer to another customer account must yield no content.
- Another requirement can mandate background jobs verify data scope prior to generating files; swapping customer IDs or changing permissions after queuing must behave per policy.
- The currently recorded low level lacks sufficient basis because unverified paths remain. Gather more evidence, re-assess, or choose an approved limited operational scope.
- The QA lead should only sign acceptance if properly delegated authority and necessary conditions are met. Signing to meet a release date does not resolve gaps.
- Changing customer models, adding download paths, modifying permissions, or finding isolation bugs are reassessment triggers.

## 13. Lesson Deliverables

For a concrete security risk, learners must be able to produce:

1. A scenario description with assets, conditions, consequences, and scope.
2. A confirmed risk owner assignment with decision limits and escalation paths.
3. A treatment plan with control owners, implementers, and deadlines.
4. Security requirements tied to tests and required evidence levels.
5. A residual risk assessment separated from projected targets.
6. A properly authorized decision record with conditions and expiration.
7. Tracking, handoff, and post-change reassessment mechanisms.

The outputs must answer: **who is accountable for managing the risk, who implements controls, who holds acceptance authority, what evidence backs the decision, and what forces a review**.
