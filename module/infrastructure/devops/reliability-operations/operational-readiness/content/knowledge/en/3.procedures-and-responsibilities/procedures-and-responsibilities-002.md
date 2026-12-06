# Identifying Proposers, Evaluators, and Decision Makers for Operational Go-Live

A service should enter production only when the organization knows who is proposing the deployment, who is verifying readiness evidence, and who holds authority to decide whether to accept residual risk. These three roles form the core control mechanism of an Operational Readiness Review (ORR). Without clear separation, the development team may self-certify readiness, operations may receive handover without the right to refuse, or the meeting may end with no one accountable for the final decision.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, defining these roles directly supports pre-production readiness assessment: from ownership, SLI/SLOs, and system capacity to alerting, runbooks, and incident response. The proposer prepares the package and requests a decision; evaluators inspect evidence within their areas of expertise; and the decision maker weighs the results, impact, and risk-acceptance authority to issue a deployment conclusion. After the decision, a designated receiving person or team must explicitly accept responsibility for maintaining the service.

## 1. Why Separate the Three Roles?

ORR is an evidence-based risk governance decision. Documentation can look complete on paper while still lacking actionable alerts, an on-call responder, tested recovery, or clarity on how dependent systems react to failures. The team that built the service usually understands the design and delivery schedule well, but may not see the full impact on operations, customer support, security, or connected systems.

The three core roles serve distinct purposes:

- **Proposer:** Presents the service, deployment scope, collected evidence, remaining gaps, and recommended deployment option.
- **Evaluator/Reviewer:** Independently examines evidence within their domain of expertise, asks probing questions, identifies risks, and records conditions or unmet items.
- **Decision Maker:** Holds delegated authority to issue a go/no-go conclusion within their scope, ensures risks are remediated or properly accepted, and takes accountability for the decision.

Separating these roles avoids three common misconceptions. First, completing development work does not equal proving the service is operationally ready. Second, an evaluator offers expert judgment but does not automatically own the deployment decision. Third, a decision maker cannot shift responsibility by saying "the teams agreed in the meeting"; the conclusion and accountable person must be explicitly recorded.

In small teams, one person may wear multiple hats if organizational policy allows and risk is low. However, for critical services, sensitive data, or high-impact changes, independent evaluation should be present and approval authority should be separated from the person executing the change. If a role is combined, the record must state who covers each responsibility and why that arrangement is appropriate.

## 2. The Proposer: Preparing the Package and Requesting a Decision

The proposer is typically the service owner, technical lead, delivery lead, or designated release coordinator. This role is responsible for submitting a verifiable proposal—not merely announcing that the project team is done.

The proposer must:

1. Identify the service, version, environment, scope of change, and target production launch date.
2. Describe critical business journeys, user cohorts, and dependent systems.
3. Designate the business owner, technical owner, receiving operations team, and escalation contacts.
4. Gather evidence for SLI/SLOs, dashboards, alerts, capacity, testing, security, backup/restore, runbooks, rollback, and incident response.
5. Mark each criterion as met, unmet, not applicable, or requiring an exception; attach evidence links and verification timestamps.
6. Declare residual risks, assumptions, unconfirmed dependencies, and deployment impact.
7. Recommend a specific outcome: go, conditional go, no-go, or defer; explain any conditions and mitigations.
8. Ensure participating groups receive materials early enough to review thoroughly.

The proposer is accountable for the honesty and traceability of the package. If a dashboard was just created and lacks data, it must not be presented as proof that alerting works. If a runbook has not been rehearsed, the current level of verification must be stated clearly. If a dependency has no confirmed owner, highlight it as a gap and propose how to address it.

The proposer does not unilaterally accept risks outside their authority. Development's agreement to deploy or fix bugs does not replace approval from the business owner, risk manager, security, or production change authority.

### Package the Proposer Must Submit

An ORR package typically includes the following components:

| Component | Minimum Contents | What the Proposer Must Prove |
|---|---|---|
| Service profile | Purpose, users, value, scope, and owners | Which service is under review and who is accountable |
| Release scope | Version, changes, environment, deployment schedule, and rollback plan | Which specific change the proposed decision applies to |
| Architecture and dependencies | Flow diagrams, upstream/downstream systems, vendors, and failure points | How far impact can propagate |
| Reliability | SLI/SLOs, baseline data, error budget, and dashboards | The service is measured with meaningful indicators |
| Capacity | Expected load, load tests, limits, scaling, and headroom | The system can sustain expected demand |
| Observability and alerting | Logs, metrics, traces, thresholds, routing, and action guidance | On-call responders can detect and triage issues |
| Operations and incidents | Runbooks, on-call schedule, escalation, incident process, and support contacts | Someone is taking intake and knows how to handle incidents |
| Recovery | Backups, restore, RTO/RPO if applicable, recovery tests, and rollback | A verified recovery path exists |
| Security and data | Access permissions, secrets, data classification, controls, and review findings | Security and data risks have been assessed |
| Residual risks | Description, severity, owner, mitigations, and due dates | The decision maker has sufficient context to weigh trade-offs |

Not every service requires the same depth for every piece of evidence. The proposer must justify any "not applicable" items based on actual scope and risk rather than leaving them blank or marking them met by default.

## 3. Evaluators: Inspecting Evidence by Domain Expertise

Evaluators are tasked with verifying whether the evidence supports a readiness conclusion. They must inspect both content and evidence quality: whether data matches the version and environment being deployed, whether tests represent expected load, whether on-call responders actually receive alerts, and whether recovery steps were executed rather than merely written down.

Not every evaluator needs to attend every ORR. Reviewers are selected based on service risk, architecture, and data type. A payment-processing service may require security, data, financial, and reconciliation reviews; a low-impact internal API may only require the service owner, SRE/operations, and a primary consumer representative.

### Common Evaluator Groups

| Evaluator Group | Review Scope | Typical Questions |
|---|---|---|
| SRE/Operations | SLI/SLOs, dashboards, alerts, on-call, runbooks, incident response, and recovery | When the service degrades, how do on-call responders detect it and act? |
| Architecture or Platform | Boundaries, dependencies, resilience, technical limits, and deployment model | Have single points of failure, critical dependencies, and system limits been addressed? |
| Security | Authentication, authorization, secrets, attack surface, vulnerabilities, and security controls | Are there risks that must block release or require risk-owner acceptance? |
| Data and Privacy | Classification, storage, transit, access, retention, deletion, and data recovery | Is data protected and handled per requirements? |
| QA/Testing | Functional, integration, regression, load, fault, and rollback testing | Have critical journeys and failure scenarios been verified? |
| Business Owner | User journeys, impact severity, critical timing, and fallback options | Which business outcomes could be affected and what disruption is acceptable? |
| Support/Service Desk | Intake channels, support guides, notifications, and escalation | When users report errors, who does support look up and escalate to? |
| Consumer/Dependency Owners | Integration contracts, compatibility, change schedules, and coordination | Are connected systems ready and staffed with points of contact? |
| Compliance/Legal or Risk | Control obligations, auditability, retention, and risk acceptance | Are there mandatory requirements or exceptions needing formal approval? |

Evaluators must explicitly state the scope they reviewed. A security reviewer cannot certify a runbook on behalf of operations; a performance evaluator cannot independently sign off on privacy obligations. Expert opinions carry weight only within the bounds of the evidence inspected and the reviewer's authority.

### How to Assess Evidence Quality

Useful evidence must answer four questions:

- **Relevant:** Does the evidence match the exact service, version, environment, and journey under review?
- **Verifiable:** Are there links to dashboards, test reports, tickets, logs, drill records, or control outputs?
- **Recent enough:** Does the data reflect the current state after the latest changes?
- **Convincing:** Is the measurement or test method appropriate for the risk being evaluated?

For example, a dashboard screenshot captured during zero traffic does not prove the system handles peak load. A written runbook does not prove on-call responders have access or know how to run it. A load test report from an earlier version does not automatically represent the upcoming release if architecture or configuration has changed.

Evaluators should classify findings by severity:

| Finding Severity | Meaning | Recommended Handling |
|---|---|---|
| Blocker | Missing control or evidence preventing safe acceptance under mandatory criteria | Halt decision; require remediation or properly authorized exception if policy permits |
| Major | Significant risk that could affect critical journeys or recovery capability | Requires remediation plan, owner, and due date; typically resolved before go-live |
| Minor | Limited-impact gap with clear temporary controls | May be considered for conditional go if accepted by an authorized role |
| Observation | Improvement opportunity or question that does not alter the current conclusion | Log in backlog and track through an appropriate workflow |

Severity labels may vary across organizations. What matters is agreeing on classification criteria, impact definitions, and handling authority before the meeting so one reviewer does not treat a finding as a blocker while another treats it as a footnote.

Evaluators must distinguish "no evidence" from "proven no risk". If restore has not been tested, the accurate status is unverified. If it is unknown which consumers still call an API, that is a scope gap. Never infer that a system is safe simply because no incident has occurred yet.

## 4. The Decision Maker: Owning the Go/No-Go Conclusion

The decision maker is the individual or role authorized by the organization to allow, defer, or reject putting a service into operations. Depending on the governance model, this may be a service owner with production authority, a release authority, a change manager, a change advisory board chair, or an accountable executive. The title matters less than having authority defined in advance and commensurate with risk level.

The decision maker must:

1. Confirm the decision scope: service, version, environment, change, and timing.
2. Review evaluation findings and verify that required specialist groups participated.
3. Identify blockers, residual risks, deployment conditions, and mitigations.
4. Verify that the person accepting each risk holds proper authority and understands the impact.
5. Weigh benefits, urgency, business impact, and rollback capability.
6. Issue a clear conclusion stating rationale, conditions, accountable owners, and review dates.
7. Ensure the receiving operations team has access, on-call coverage, documentation, and contacts prior to handover.

The decision maker does not need to re-run every test personally. They must ensure evidence is trustworthy, key reviews were completed, and the decision sits within their authority. When a risk exceeds their authority, it must be escalated to the risk owner or higher approval tier; it cannot be legitimized with a claim of "verbal agreement".

### Distinguishing Decision Authority from Risk Acceptance Authority

A go-live decision often involves multiple types of acceptance:

- **Operational acceptance:** The receiving team or manager agrees to take on-call, alerts, runbooks, and support responsibilities.
- **Business acceptance:** The business owner confirms journey impact, tolerable downtime, and user support plans.
- **Security or data acceptance:** An authorized risk owner accepts security, privacy, or data exceptions per policy.
- **Production change authorization:** The release/change authority confirms the change executes within the approved window and conditions.

These authorities may sit with one person in a small organization, but usually belong to different roles. Holding authority to approve a change does not automatically grant authority to accept all security or business risks. The ORR decision maker must verify that mandatory sign-offs are in place before issuing a conclusion.

A single general sign-off should not replace specialist approvals. If policy requires a security risk owner to approve an exception, the release decision maker cannot bypass that requirement on their own. If operations has not agreed to accept the service, the handover gap must be resolved or covered by an explicitly authorized interim intake arrangement.

### When the Decision Maker Disagrees with a Reviewer

Disagreements must be resolved through evidence and authority:

1. The reviewer states the finding, relevant criterion, evidence, and potential consequences.
2. The proposer provides additional evidence or a mitigation plan.
3. If disagreement persists, escalate to the risk owner or authorized authority per policy.
4. Record the dissenting view, final decision, risk acceptor, and rationale.

The decision maker may choose an option different from a reviewer's recommendation if they hold authority and policy allows it. However, they must record the basis and who bears accountability for accepting the risk. A control mandated by law or internal policy cannot be overridden solely by an ORR meeting decision.

## 5. Downstream Roles After the Decision

The three primary roles do not cover all operational work. After go-live, someone must assume responsibility for sustaining the service alongside supporting roles defined by the organizational model.

| Related Role | Pre-Deployment Responsibilities | Post-Deployment Responsibilities |
|---|---|---|
| Service owner | Confirm scope, owners, reliability targets, and ORR package | Accountable for service lifecycle, risk, and continuous improvement |
| Business owner | Confirm journeys, impact levels, and priorities | Monitor business outcomes and prioritize during disruptions |
| Operations/SRE owner | Evaluate observability, alerting, on-call, runbooks, and recovery | Monitor health, handle alerts, coordinate operations, and respond to incidents |
| Incident commander or incident lead | Verify command model and escalation | Coordinate incident response according to severity |
| Change/release manager | Confirm change process, window, and rollback | Track execution and coordinate halt or rollback |
| Support/service desk | Confirm intake channels and support guides | Log user reports, communicate, and escalate |
| Consumer/dependency owner | Confirm compatibility, integration tests, and contacts | Coordinate changes and troubleshoot cross-system failures |
| Risk/security owner | Evaluate controls and decide exceptions within authority | Track risks, exceptions, and remediation actions |

One person may serve as both service owner and proposer. However, post-go-live responsibilities must be explicitly handed over if the development team is not the on-call operations team. Having "sent the documentation" does not complete handover; the receiving team must confirm they have access, understand alert routing, know how to call support, and have enough context to perform their duties.

## 6. Using a RACI Matrix to Clarify Responsibilities

RACI expresses who executes, who holds ultimate accountability, who is consulted, and who is informed:

- **R — Responsible:** The person directly executing the work.
- **A — Accountable:** The person ultimately accountable for ensuring the outcome; there should be one A role per decision activity.
- **C — Consulted:** Those consulted before completing the work or decision.
- **I — Informed:** Those notified of the outcome.

The example matrix below uses common roles. Organizations must adapt it to their policies and actual structure:

| Activity | Proposer / Service team | SRE / Operations | Domain Reviewer | Business owner | Decision maker |
|---|---|---|---|---|---|
| Define scope and service profile | R | C | I | C | A |
| Prepare technical evidence | R | C | C | I | I |
| Confirm on-call schedule and runbooks | R | A/R | C | I | I |
| Evaluate security and data | C | C | A/R | I | I |
| Evaluate business journeys and impact | C | I | C | A/R | I |
| Aggregate findings and risks | R | R | R | C | A |
| Propose go/no-go option | R | C | C | C | A |
| Decide operational go-live | I | C | C | C | A/R |
| Accept domain risk within authority | C | C | R/C | C | Per authorized risk owner |
| Confirm operational handover | R | A/R | C | I | I |
| Track post-go-live conditions | R | A/R | C | C | I |

This matrix is a reference example, not a mandatory assignment. For security activities, A usually belongs to the security/risk owner per policy; for business activities, the business owner must remain accountable for criteria and impact. Do not force every type of accountability into the single decision maker column.

When using RACI, check three things:

1. Every critical activity has one defined A role.
2. The person holding A has sufficient authority and capability to bear accountability.
3. Those holding R have the resources, access, and time to execute.

Having multiple As for the same decision easily leads to parties assuming the other will decide. Having no R leaves work undone. If a reviewer both produced the evidence and evaluates it without independent verification in a high-risk scenario, record it and establish compensating controls.

## 7. The ORR Process from Proposal to Decision

The process below helps roles coordinate in a verifiable sequence. Depending on scale, ORR can be a formal meeting or an auditable approval workflow inside a change management system.

### Step 1: Define Scope and Authorities

The proposer specifies the service, version, changes, environment, affected journeys, and target timing. The service owner confirms the scope. The facilitator identifies the decision maker and required reviewers based on criticality, data, dependencies, and risk.

Before sending meeting invites, it must be clear who holds decision authority, who can accept each risk category, and which team will accept operations. If these roles cannot be identified, that is a governance issue to resolve before ORR.

### Step 2: Prepare and Submit Evidence

The proposer completes the ORR package, links to evidence, and marks each criterion's status. Every unmet item needs an impact description, owner, remediation plan, and target due date. The proposer shares materials ahead of the agreed deadline so reviewers can pre-read.

Do not submit only a summary slide full of green boxes. Reviewers must be able to access source data or original reports sufficient to verify conclusions. If access to evidence is restricted, the proposer must arrange appropriate permissions prior to the review.

### Step 3: Pre-Meeting Review

Reviewers inspect materials in their domains and log questions and findings. Minor issues can be resolved directly during this stage. Severe findings must be surfaced to the proposer and decision maker before the meeting to avoid last-minute unexamined risks.

Reviewers record results in a structured format:

- Related criterion or control.
- Evidence inspected and timestamp.
- Assessment: met, unmet, insufficient evidence, or not applicable.
- Impact severity and rationale.
- Required action, owner, and due date.

### Step 4: Conduct the ORR Session

The facilitator or decision maker confirms goals and scope, after which the proposer presents the service, critical journeys, self-assessment results, and residual risks. Reviewers present findings by severity and walk through evidence. The business owner confirms business impact; operations confirms intake capability.

The meeting should focus on items that can change the decision: blockers, severity of impact, mitigations, deployment conditions, rollback capability, and risk-acceptance authority. Items already met can be acknowledged via pre-read records without re-presenting everything.

### Step 5: Decide and Record

The decision maker reviews evaluation results, mandatory approvals, and residual risks. The conclusion must map to one of the agreed statuses. For conditional go, explicitly record conditions, accountable owners, due dates, verification evidence, and automatic halt triggers if violated.

Do not accept vague conditions such as "monitor closely after production launch" without specifying metrics, thresholds, on-call responders, and actions when thresholds are breached. Every exception must state the risk acceptor and scope of validity.

### Step 6: Handover and Condition Checks

Before deployment, operations confirms receipt of documentation, access, dashboards, alerts, runbooks, on-call schedules, and contacts. The release manager confirms the deployment window, rollback plan, and who has authority to halt the change. If prerequisites are incomplete, the decision status must be revisited.

### Step 7: Post-Deployment Monitoring

During hypercare, the team monitors SLI/SLOs, errors, latency, capacity, alerts, and user feedback per plan. If go-live conditions no longer hold, the designated owner holds authority to trigger rollback, reduce traffic, or escalate. Closing hypercare requires confirmed handover into steady-state operations.

## 8. Decision Statuses and Conditions for Use

Organizations should define decision statuses before starting ORR. Four commonly used statuses are:

| Status | Meaning | Typical Conditions |
|---|---|---|
| GO | Approved to deploy within the stated scope | Mandatory criteria met, required reviewers evaluated, owners and ops ready, residual risk within approved appetite |
| CONDITIONAL GO | Approved to deploy with bounded and controlled conditions | No policy blockers; conditions, owners, due dates, verification methods, and breach actions explicitly recorded |
| NO-GO | Not approved to deploy | Blockers exist, mandatory approvals missing, operational capability lacking, or risk exceeds acceptance authority |
| DEFERRED | Cannot yet decide due to missing information or poor timing | Incomplete evidence, key reviewers absent, unclear change scope, or additional evaluation needed |

CONDITIONAL GO is not a way to rename a NO-GO. Use it only when risk can be bounded by concrete measures and policy allows it. For example, a staged rollout by user cohort behind a feature flag, traffic limits, and heightened monitoring may proceed if rapid kill-switch capability and on-call coverage are proven. Do not issue conditional go when no one receives alerts, rollback is unknown, critical vulnerabilities are unresolved, or mandatory approvals are missing.

DEFERRED also differs from NO-GO. Deferred means there is insufficient basis to conclude; NO-GO means there is sufficient basis to reject deployment at the current scope. Neither permits deployment until a new valid decision is made.

### Example Deployment-Blocking Criteria

- No service owner or no identifiable team accepting operational responsibility.
- No on-call coverage or escalation path for a service requiring continuous support.
- Critical journeys lack error detection or alerts fail to reach the right team.
- No rollback/mitigation plan suited for a high-risk change.
- Data recovery has not been verified where data loss would carry severe consequences.
- Critical security or privacy risk has neither been remediated nor accepted with proper authority.
- Known capacity cannot meet expected load and protective limits are absent.
- Critical consumers have not confirmed compatibility, creating widespread disruption risk.

This list must be tailored to policy and context. Marking a criterion not applicable requires justification and confirmation from an authorized role; do not drop criteria simply to reach a go status.

## 9. Recording Decisions and Tracking Actions

An ORR decision needs an audit trail so others understand what was reviewed, who participated, and why the service was approved or rejected. Minutes stating only "agreed to deploy" do not provide traceability.

### Minimum Contents of a Decision Record

| Field | Contents |
|---|---|
| Decision ID | Unique identifier of the decision |
| Service and scope | Service name, version, environment, change, and affected journeys |
| Timestamp | Meeting date/time and when the decision takes effect |
| Proposer | Role/team name and person accountable for the package |
| Evaluators | Reviewers, domain scopes, and findings |
| Decision maker | Authorized person and delegation basis if applicable |
| Risk acceptors | Risk owners, risk types, scope, and expiration |
| Conclusion | GO, CONDITIONAL GO, NO-GO, or DEFERRED |
| Evidence | Links to package, dashboards, test results, and approvals |
| Conditions and exceptions | Details, owners, due dates, verification method, and expiration conditions |
| Open actions | Severity, assignee, due date, and status |
| Deployment plan | Window, guardrails, rollback, hypercare, and exit criteria |

Example YAML decision record:

~~~yaml
operational_readiness_decision:
  id: "ORR-ORDER-2026-014"
  service: "Order Processing API"
  release:
    version: "2.4.0"
    environment: "production"
    change: "Add order status event publishing flow"
  roles:
    proposer: "Service team lead"
    evaluators:
      - role: "SRE/Operations"
        scope: "SLI/SLO, alerting, runbook, on-call"
        result: "approved_with_conditions"
      - role: "Security reviewer"
        scope: "Service identity and secret handling"
        result: "approved"
    decision_maker: "Production release authority"
    business_owner: "Order business owner"
    operations_receiver: "Application operations team"
  decision:
    status: "CONDITIONAL_GO"
    decided_at: "2026-12-01T10:00:00+07:00"
    rationale: "Bounded rollout scope, active monitoring, and verified rollback"
  conditions:
    - item: "Monitor age of pending events"
      owner: "Application operations"
      due: "Before hypercare ends"
      evidence: "Dashboard and alert test"
  risk_acceptances:
    - risk: "Increased event publishing latency during load spikes"
      owner: "Service owner"
      expires: "After 7 days of monitoring"
  rollback:
    trigger: "Error rate exceeds approved threshold or queue grows continuously"
    owner: "Release manager"
~~~

This is an illustrative example of how to structure information, not a mandatory schema. Role names, statuses, and timelines must align with the organization's change management system. Real records must link to evidence and approver identities in an access-controlled system.

### Managing Post-Decision Conditions

Each condition needs:

- A verifiable description and completion criteria.
- One primarily accountable owner.
- A due date and verification timing.
- An evidence source for reviewers or the decision maker to confirm.
- Actions if the condition is unmet, including halting rollout, rolling back, or escalating as appropriate.

Do not close an action simply because a ticket exists. The ticket must contain evidence showing the control was implemented or the risk was addressed under proper authority. If a condition changes or expires incomplete, the validity of the decision must be re-evaluated.

## 10. Practical Example: Deciding Production Go-Live for Order Processing API

Suppose a team is preparing to deploy a new version of the order processing service. The change adds event publishing so the fulfillment system receives order status updates. The service directly affects the ordering journey and depends on a database, event broker, payment system, and fulfillment system.

**Proposer:** The service team lead assembles the package, describes the change, and provides load test results, dashboards, alerts, runbooks, rollback test results, and the consumer list. They declare one risk: event age may rise during traffic spikes.

**Evaluators:** SRE checks queue metrics and alerts; QA reviews integration and retry test results; the security reviewer checks service identity and broker permissions; the business owner confirms the impact if order status updates are delayed; the fulfillment team confirms consumer compatibility.

**Decision Maker:** The production release authority reviews the results, confirms no blockers remain, and checks that both the business owner and operations receiver have confirmed their scope of responsibilities. This person holds authority to authorize the release but does not replace mandatory security sign-off.

During the ORR session, the SRE reviewer discovers that the queue-age alert was created but its routing to on-call responders had never been tested. The proposer supplies alert-test evidence confirming the on-call responder receives the notification. The team also proposes a percentage-based traffic rollout, sets rollout halt thresholds, and keeps the ability to disable the event-publishing flow.

If the alert test succeeds, rollback has been rehearsed, and no blockers remain, the decision maker may select CONDITIONAL GO with the condition of monitoring queue age during hypercare, assigning an operations owner and end date. If alert routing still fails or no on-call team accepts responsibility, the proper decision is NO-GO until the gap is resolved.

This example shows the decision is not based solely on how many boxes are checked met. The proposer supplies information; evaluators verify controls; the decision maker weighs risk and authority; and operations confirms it can assume post-deployment responsibility.

## 11. Common Mistakes When Assigning Roles

**The proposer evaluates and approves everything themselves.** This undermines independence, especially under schedule pressure. Include reviewers from operations, security, or business based on risk level and designate an authorized decision maker.

**Many attendees, no decision maker.** Meetings end in broad consensus without anyone accountable. Designate the decision maker before the meeting and log them in the decision record.

**Confusing reviewers with approvers.** Reviewers issue expert assessments within their scope. The decision maker owns the deployment conclusion; risk owners approve exceptions within their authority.

**No operational receiver.** Development finishes a release with no one assigned to receive alerts or handle incidents. Confirm the operations receiver, access permissions, on-call roster, and escalation path before deploying.

**Verbal risk acceptance.** Saying "everyone agreed" fails to show who had authority, which risk was accepted, and until when. Record the decision, accountable owner, rationale, and expiration.

**Using conditional go to dodge blockers.** Conditions without owners, due dates, evidence, or breach actions provide no real control. Use conditional go only for boundable risks permitted by policy.

**Failing to update decisions when scope changes.** If version, architecture, data, consumers, or deployment timing change significantly, old evidence may no longer apply. Re-evaluate scope and the decision whenever initial assumptions stop holding.

**Failing to track post-go-live conditions.** A conditional decision is only meaningful when conditions are monitored and closed on time. Tie every condition to an owner, evidence, and verification checkpoint.

## 12. Role Confirmation Checklist Before Closing ORR

Before recording the final decision, the facilitator can verify:

- The proposer is designated and accountable for the completeness and accuracy of the package.
- The service scope, version, environment, and evaluated change are clear.
- Required reviewers based on risk were invited and issued results within their domain scope.
- Blocker, major, minor, and observation findings are clearly logged with evidence and owners.
- The business owner confirmed journeys, impact, and acceptable disruption levels.
- The operations receiver confirmed ability to receive alerts, use runbooks, staff on-call, and escalate.
- Security, data, or other risk exceptions were accepted by authorized individuals.
- The decision maker is identified, authorized, and present or represented via valid delegation.
- The go/no-go conclusion along with rationale, conditions, due dates, and accountable owners is recorded.
- Deployment, rollback, hypercare, and halt criteria are agreed upon.

If a mandatory role is missing or decision authority cannot be established, ORR cannot conclude with a valid deployment decision. Record the gap, assign an owner to resolve it, and defer the decision until conditions are met.

When proposer, evaluators, and decision maker are clearly assigned, ORR becomes an accountable and auditable process. Every conclusion connects to evidence, every risk has an owner, and every deployment condition has a verification method. As a result, production go-live decisions can be explained, executed, and revisited whenever operational context changes.
